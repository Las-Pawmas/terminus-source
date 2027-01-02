# frozen_string_literal: true

require "hanami/boot"
require_relative "initializers/opentelemetry" if ENV["TERMINUS_OTEL_ENABLED"] == "true"

Terminus::Aspects::Jobs::Booter.new.call
