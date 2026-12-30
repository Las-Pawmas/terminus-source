# frozen_string_literal: true

# Run separately with bundle exec ruby spec/telemetry_smoke.rb. No database or Collector needed.
ENV["TERMINUS_OTEL_APP_TRACING"] = "true"
ENV["TERMINUS_OTEL_OTLP_ENABLED"] = "false"
ENV["OTEL_TRACES_EXPORTER"] = "none"

require "rack"
require "rack/mock"
require "stringio"
require_relative "../config/initializers/opentelemetry"

pg = OpenTelemetry::Instrumentation::PG::Instrumentation.instance.tracer
app = Rack::Builder.new do
  use *OpenTelemetry::Instrumentation::Rack::Instrumentation.instance.middleware_args
  run lambda { |_env|
    pg.in_span("private-marker", kind: :client,
               attributes: {"db.operation" => "SELECT", "db.statement" => "private-marker"}) do |span|
      span.add_event("private-marker")
      span.status = OpenTelemetry::Trace::Status.error("private-marker")
    end
    [200, {}, ["ok"]]
  }
end.to_app

client = Rack::MockRequest.new(app)
original = $stdout
begin
  output = StringIO.new
  $stdout = output
  %w[/login /up /devices/new /devices?query=private-marker].each { |path| client.get(path) }
  client.post("/devices")
  raise "Unexpected span for excluded request" unless output.string.empty?

  client.get("/devices/12345", "HTTP_USER_AGENT" => "private-marker")
ensure
  $stdout = original
end

records = output.string.lines.map { |line| JSON.parse(line) }
raise "Expected two spans" unless records.size == 2
raise "Sensitive attribute exported" if output.string.include?("private-marker")

server = records.find { |record| record["kind"] == "server" }
child = records.find { |record| record["kind"] == "client" }
raise "Unexpected route" unless server.fetch("name") == "GET /devices/:id"
raise "Unexpected operation" unless child.fetch("name") == "postgresql SELECT"
raise "Trace mismatch" unless child.fetch("trace_id") == server.fetch("trace_id")
raise "Parent mismatch" unless child.fetch("parent_span_id") == server.fetch("span_id")

puts "PASS: route selection, normalization, redaction and PostgreSQL parent correlation"
