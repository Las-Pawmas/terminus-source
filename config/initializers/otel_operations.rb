# frozen_string_literal: true

module Terminus
  module Telemetry
    # Sidekiq uses a Hash as its carrier. Never inject into HTTP.rb headers.
    class JobPropagation < OpenTelemetry::Trace::Propagation::TraceContext::TextMapPropagator
      def inject(carrier, **options)
        return unless carrier.instance_of?(Hash) && carrier.key?("jid")
        # A suppressed Sidekiq poller must not overwrite a delayed job's traceparent.
        return if OpenTelemetry::Common::Utilities.untraced?

        super
      end
    end

    # Measure application outcomes independently of trace sampling.
    class Operations
      def initialize(app = nil)
        @app = app
      end

      def self.setup
        meter = OpenTelemetry.meter_provider.meter("terminus")
        @count = meter.create_counter("terminus.operations")
        @logger = OpenTelemetry.logger_provider.logger(name: "terminus")
      end

      def self.record(operation, outcome)
        return unless @count

        fields = {"operation" => operation, "outcome" => outcome}
        @count.add(1, attributes: fields)
        @logger.on_emit(body: "Terminus #{operation} #{outcome}", severity_text: "INFO", attributes: fields)
      rescue StandardError
        warn "Terminus operation telemetry failed"
      end

      def call(*args)
        if @app
          env = args.first
          return @app.call(env) if Telemetry.skip_request?(env)

          path = env["PATH_INFO"]
          method = env["REQUEST_METHOD"]
          measure(Telemetry.route(path, method)) do
            result = @app.call(env)
            effective = env["REQUEST_METHOD"]
            if method == "POST" && %w[PUT DELETE].include?(effective) && Telemetry.route(path, effective)
              OpenTelemetry::Trace.current_span.set_attribute("terminus.form.method", effective)
            end
            result
          end
        else
          measure("job") { yield }
        end
      end

      private

      def measure(operation)
        outcome = "exception"
        result = yield
        outcome = operation == "job" ? "completed" : "#{result.first.to_i / 100}xx"
        result
      ensure
        Operations.record(operation, outcome)
      end
    end
  end
end
