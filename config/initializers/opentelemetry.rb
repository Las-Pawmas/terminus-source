# frozen_string_literal: true

require "json"
require "rack/events"
require "opentelemetry/sdk"
require "opentelemetry/instrumentation/rack"

module Terminus
  module Telemetry
    APP_TRACING = ENV["TERMINUS_OTEL_APP_TRACING"] == "true"
    SIGNALS = APP_TRACING && ENV["TERMINUS_OTEL_OTLP_ENABLED"] == "true" && ENV["TERMINUS_OTEL_SIGNALS"] == "true"
    # Explicit route templates keep new endpoints private until reviewed.
    ROUTES = {
      "GET" => %w[
        / /devices /devices/:id /devices/new /devices/:id/edit /devices/:id/logs /devices/:id/logs/:id
        /designs /designs/:id /designs/new /designs/:id/edit /designs/:id/clone/new /designs/:id/export
        /extensions /extensions/new /extensions/:id/edit /extensions/gallery /extensions/:id/clone/new
        /extensions/:id/exchanges /extensions/:id/exchanges/new /extensions/:id/exchanges/:id/edit
        /extensions/:id/export /extensions/:id/preview /extensions/:id/sources /extensions/:id/sensors
        /firmware /firmware/:id /firmware/new /firmware/:id/edit /models /models/:id /models/new
        /models/:id/edit /models/:id/clone/new /models/:id/export /playlists /playlists/:id
        /playlists/new /playlists/:id/edit /playlists/:id/clone/new /playlists/:id/items
        /playlists/:id/items/:id /playlists/:id/items/new /playlists/:id/items/:id/edit
        /playlists/:id/mirror/edit /playlists/:id/screens /playlists/:id/screens/:id /screens
        /screens/:id /screens/new /screens/:id/edit /users /users/:id /users/new /users/:id/edit
        /api/display /api/devices /api/devices/:id /api/playlists /api/playlists/:id /api/screens
        /api/screens/:id
      ].freeze,
      "POST" => %w[
        /devices /designs /designs/:id/clone /designs/import /extensions /extensions/gallery
        /extensions/import /extensions/:id/build /extensions/:id/clone /extensions/:id/exchanges
        /firmware /models /models/:id/clone /models/import /playlists /playlists/:id/clone
        /playlists/:id/items /screens /users /bulk/devices/import
      ].freeze,
      "DELETE" => %w[
        /devices/:id /devices/:id/logs/:id /designs/:id /extensions/:id /extensions/:id/exchanges/:id
        /firmware/:id /models/:id /playlists/:id /playlists/:id/items/:id /screens/:id
        /bulk/devices/:id/logs /bulk/firmware
      ].freeze,
      "PUT" => %w[
        /devices/:id /designs/:id /extensions/:id /extensions/:id/exchanges/:id /firmware/:id
        /models/:id /playlists/:id /playlists/:id/items/:id /playlists/:id/mirror /screens/:id
        /users/:id
      ].freeze
    }.freeze

    def self.route(path, method = "GET")
      return "/up" if path == "/up" && method == "GET"
      return unless APP_TRACING && path.is_a?(String) && path.ascii_only? && !path.include?(":")

      template = path.gsub(%r{/[0-9]+(?=/|\z)}, "/:id")
      return template if ROUTES[method]&.include?(template)

      # Browser forms can arrive as POST before Rack applies a method override.
      template if method == "POST" && (ROUTES["PUT"].include?(template) || ROUTES["DELETE"].include?(template))
    end

    def self.skip_request?(env)
      return true unless env["QUERY_STRING"].to_s.empty?

      template = route(env["PATH_INFO"], env["REQUEST_METHOD"])
      template.nil? || (template == "/up" && env["HTTP_X_TERMINUS_TRACE"] != "1")
    end

    # Project the same small diagnostic record into both JSON and OTLP.
    class DiagnosticExporter
      EXPORT = OpenTelemetry::SDK::Trace::Export

      def initialize(service_name, target: nil)
        @service_name = service_name
        @target = target
        @resource = OpenTelemetry::SDK::Resources::Resource.create("service.name" => service_name)
      end

      def export(spans, timeout: nil)
        safe = spans.filter_map { |span| filtered(span) }
        safe.each { |span| log(span) }
        return EXPORT::SUCCESS if safe.empty? || !@target

        @target.export(safe, timeout:)
      rescue StandardError
        warn "OpenTelemetry diagnostic export failed"
        EXPORT::FAILURE
      end

      def force_flush(timeout: nil) = @target&.force_flush(timeout:) || EXPORT::SUCCESS
      def shutdown(timeout: nil) = @target&.shutdown(timeout:) || EXPORT::SUCCESS

      private

      def filtered(span)
        case [span.kind, span.instrumentation_scope.name]
        when [:server, "OpenTelemetry::Instrumentation::Rack"] then http_span(span)
        when [:client, "OpenTelemetry::Instrumentation::Redis"]
          return if span.parent_span_id == OpenTelemetry::Trace::INVALID_SPAN_ID

          op = span.name.to_s.upcase
          op = "OTHER" unless %w[GET SET DEL EXISTS EXPIRE PING LPUSH SADD ZADD MGET PIPELINED].include?(op)
          dependency(span, "valkey #{op}", {"db.system.name" => "redis", "db.operation.name" => op})
        when [:producer, "OpenTelemetry::Instrumentation::Sidekiq"],
             [:consumer, "OpenTelemetry::Instrumentation::Sidekiq"]
          action = span.kind == :producer ? "enqueue" : "process"
          dependency(span, "sidekiq #{action}", {"messaging.system" => "sidekiq"})
        when [:client, "OpenTelemetry::Instrumentation::HTTP"]
          method = span.attributes&.values_at("http.request.method", "http.method")&.compact&.first
          method = "OTHER" unless %w[GET PUT POST PATCH DELETE HEAD].include?(method)
          dependency(span, "http #{method}", {"http.request.method" => method})
        when [:client, "OpenTelemetry::Instrumentation::PG"] then database_span(span) if APP_TRACING
        end
      end

      def dependency(span, name, attributes)
        sanitized(span, name, attributes, span.status.code == OpenTelemetry::Trace::Status::ERROR) if APP_TRACING
      end

      def http_span(span)
        attributes = span.attributes || {}
        method = attributes["terminus.form.method"] || attributes["http.request.method"]
        route = Telemetry.route(attributes["url.path"], method)
        return unless route

        code = attributes["http.response.status_code"]
        return unless code.is_a?(Integer) && (100..599).cover?(code)

        sanitized span, "#{method} #{route}", {
          "http.request.method" => method,
          "http.route" => route,
          "http.response.status_code" => code
        }, code >= 500
      end

      def database_span(span)
        # Ignore standalone PG operations outside a traced request.
        return if span.parent_span_id == OpenTelemetry::Trace::INVALID_SPAN_ID

        operation = span.attributes&.fetch("db.operation", nil)
        operation = "OTHER" unless %w[SELECT INSERT UPDATE DELETE BEGIN COMMIT ROLLBACK EXECUTE PREPARE].include?(operation)
        sanitized span, "postgresql #{operation}", {
          "db.system.name" => "postgresql",
          "db.operation.name" => operation
        }, span.status.code == OpenTelemetry::Trace::Status::ERROR
      end

      # Never export raw URLs, SQL, status descriptions, events, links or arbitrary metadata.
      def sanitized(span, name, attributes, error)
        copy = span.dup
        copy.name = name
        copy.resource = @resource
        copy.attributes = attributes.freeze
        copy.total_recorded_attributes = copy.attributes.size
        copy.events = copy.links = nil
        copy.total_recorded_events = copy.total_recorded_links = 0
        copy.status = error ? OpenTelemetry::Trace::Status.error : OpenTelemetry::Trace::Status.unset
        copy.tracestate = OpenTelemetry::Trace::Tracestate::DEFAULT
        copy
      end

      def log(span)
        record = {
          event: "otel.span",
          service_name: @service_name,
          trace_id: span.hex_trace_id,
          span_id: span.hex_span_id,
          parent_span_id: span.parent_span_id.unpack1("H*"),
          name: span.name,
          kind: span.kind,
          duration_ms: ((span.end_timestamp - span.start_timestamp) / 1_000_000.0).round(3),
          attributes: span.attributes
        }
        $stdout.puts JSON.generate(record)
      end
    end
  end
end

if Terminus::Telemetry::APP_TRACING
  require "redis"
  require "sidekiq"
  require "http"
  require "opentelemetry/instrumentation/redis"
  require "opentelemetry/instrumentation/sidekiq"
  require "opentelemetry/instrumentation/http"
  require_relative "otel_operations"
  if Terminus::Telemetry::SIGNALS
    require "opentelemetry-metrics-sdk"
    require "opentelemetry-logs-sdk"
    require "opentelemetry-exporter-otlp-metrics"
    require "opentelemetry-exporter-otlp-logs"
  end
  require "pg"
  require "opentelemetry/instrumentation/pg"
end

OpenTelemetry::SDK.configure do |config|
  service_name = ENV.fetch("OTEL_SERVICE_NAME", "terminus-web")
  config.service_name = service_name
  processors = OpenTelemetry::SDK::Trace::Export
  if ENV["TERMINUS_OTEL_OTLP_ENABLED"] == "true"
    require "opentelemetry-exporter-otlp"
    endpoint = ENV.fetch("OTEL_EXPORTER_OTLP_TRACES_ENDPOINT")
    target = OpenTelemetry::Exporter::OTLP::Exporter.new(endpoint:)
    exporter = Terminus::Telemetry::DiagnosticExporter.new(service_name, target:)
    config.add_span_processor(processors::BatchSpanProcessor.new(exporter))
  else
    exporter = Terminus::Telemetry::DiagnosticExporter.new(service_name)
    config.add_span_processor(processors::SimpleSpanProcessor.new(exporter))
  end

  config.use "OpenTelemetry::Instrumentation::Rack",
             allowed_request_headers: [],
             allowed_response_headers: [],
             untraced_requests: Terminus::Telemetry.method(:skip_request?)
  if Terminus::Telemetry::APP_TRACING
    config.propagators = [Terminus::Telemetry::JobPropagation.new]
    config.use "OpenTelemetry::Instrumentation::Redis", db_statement: :omit, trace_root_spans: false
    config.use "OpenTelemetry::Instrumentation::Sidekiq", propagation_style: :child
    config.use "OpenTelemetry::Instrumentation::HTTP"
    config.use "OpenTelemetry::Instrumentation::PG", db_statement: :omit, propagator: "none"
  end
end

if Terminus::Telemetry::SIGNALS
  Terminus::Telemetry::Operations.setup
  Sidekiq.configure_server do |server|
    server.server_middleware { |chain| chain.add Terminus::Telemetry::Operations }
  end
end
