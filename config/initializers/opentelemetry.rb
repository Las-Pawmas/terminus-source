# frozen_string_literal: true

require "json"
require "rack/events"
require "opentelemetry/sdk"
require "opentelemetry/instrumentation/rack"

module Terminus
  module Telemetry
    APP_TRACING = ENV["TERMINUS_OTEL_APP_TRACING"] == "true"
    COLLECTIONS = %w[/devices /screens /playlists /api/devices /api/screens /api/playlists].freeze

    # Rack sees the path before Hanami resolves the route. Emit only known templates.
    def self.route(path)
      return "/up" if path == "/up"
      return unless APP_TRACING
      return "/api/display" if path == "/api/display"
      return path if COLLECTIONS.include?(path)

      match = %r{\A(/(?:api/)?(?:devices|screens|playlists))/[0-9]+\z}.match(path)
      "#{match[1]}/:id" if match
    end

    def self.skip_request?(env)
      return true unless env["REQUEST_METHOD"] == "GET" && env["QUERY_STRING"].to_s.empty?

      template = route(env["PATH_INFO"])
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
        when [:client, "OpenTelemetry::Instrumentation::PG"] then database_span(span) if APP_TRACING
        end
      end

      def http_span(span)
        attributes = span.attributes || {}
        route = Telemetry.route(attributes["url.path"])
        return unless route && attributes["http.request.method"] == "GET"

        code = attributes["http.response.status_code"]
        return unless code.is_a?(Integer) && (100..599).cover?(code)

        sanitized span, "GET #{route}", {
          "http.request.method" => "GET",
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
    config.use "OpenTelemetry::Instrumentation::PG", db_statement: :omit, propagator: "none"
  end
end
