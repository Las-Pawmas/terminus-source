# frozen_string_literal: true

require "hanami/boot"
Bundler.require :tools if Hanami.env? :development

if ENV["TERMINUS_OTEL_ENABLED"] == "true"
  require_relative "config/initializers/opentelemetry"

  use *OpenTelemetry::Instrumentation::Rack::Instrumentation.instance.middleware_args
end

run Hanami.app
