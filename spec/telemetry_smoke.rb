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
  use(*OpenTelemetry::Instrumentation::Rack::Instrumentation.instance.middleware_args)
  use Terminus::Telemetry::Operations
  use Rack::MethodOverride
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
  %w[/login /up /devices/private-marker /devices?query=private-marker].each { |path| client.get(path) }
  client.post("/login")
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

job = {"jid" => "private-marker"}
headers = HTTP::Headers.new
begin
  output = StringIO.new
  $stdout = output
  OpenTelemetry::Instrumentation::Sidekiq::Instrumentation.instance.tracer.in_span(
    "private-marker", kind: :producer, attributes: {"job.args" => "private-marker"}
  ) do
    OpenTelemetry.propagation.inject(job)
    OpenTelemetry.propagation.inject(headers)
    OpenTelemetry::Instrumentation::Redis::Instrumentation.instance.tracer.in_span(
      "private-marker", kind: :client, attributes: {"db.statement" => "private-marker"}
    ) { |span| raise "Redis span not recording" unless span.recording? }
    OpenTelemetry::Instrumentation::HTTP::Instrumentation.instance.tracer.in_span(
      "private-marker", kind: :client, attributes: {"url.full" => "private-marker", "http.method" => "GET"}
    ) { |span| raise "HTTP span not recording" unless span.recording? }
  end
  parent = job.fetch("traceparent")
  OpenTelemetry::Common::Utilities.untraced { OpenTelemetry.propagation.inject(job) }
  raise "Delayed job lost context" unless job["traceparent"] == parent
  raise "HTTP propagation" if headers["traceparent"] || headers["baggage"]
ensure
  $stdout = original
end
raise "Private dependency data exported" if output.string.include?("private-marker")
records = output.string.lines.map { |line| JSON.parse(line) }
raise "Unexpected dependencies" unless records.map { |r| r["name"] }.sort == ["http GET", "sidekiq enqueue", "valkey OTHER"]
raise "Job propagation mismatch" unless records.all? { |r| r["trace_id"] == parent.split("-")[1] }

puts "PASS: dependency redaction, job propagation, delayed jobs and HTTP isolation"

begin
  output = StringIO.new
  $stdout = output
  expected = []
  Terminus::Telemetry::ROUTES.each do |method, routes|
    routes.each do |route|
      path = route.gsub(":id", "987654")
      client.request(method, path, input: "private-marker", "HTTP_COOKIE" => "private-marker")
      expected << "#{method} #{route}"
    end
  end
  %w[PUT DELETE].each do |method|
    client.post("/devices/987654", params: {"_method" => method, "label" => "private-marker"})
    expected << "#{method} /devices/:id"
  end
  client.post("/api/devices")
  client.get("/users/123?query=private-marker")
  client.get("/devices/:id")
  client.get("/sidekiq")
ensure
  $stdout = original
end
raise "Private request data exported" if output.string.match?(/private-marker|987654/)
records = output.string.lines.map { |line| JSON.parse(line) }
actual = records.select { |r| r["kind"] == "server" }.map { |r| r["name"] }
raise "Route mismatch: #{expected - actual} / #{actual - expected}" unless actual == expected

puts "PASS: #{actual.length} route and form cases with sanitized methods and paths"
