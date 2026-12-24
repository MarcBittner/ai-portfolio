class AsksController < ActionController::API
  # A log of the largest size needs most of the memory that is free, so two are never worked on together.
  ONE_LOG = Mutex.new

  wrap_parameters false
  rescue_from InvalidInput, with: :refuse
  rescue_from(ActionDispatch::Http::Parameters::ParseError) { refuse(InvalidInput.new("The request is not valid JSON.")) }
  before_action :find_ask, except: :index

  def index
    render json: Ask::ALL.map { |ask|
      { id: ask.id, team: ask.team, role: ask.role, people_asked: ask.people_asked, quote: ask.quote,
        tool_name: ask.tool_name, kind: ask.tool::KIND, rule: ask.tool::RULE, value: ask.tool::VALUE,
        facts: ask.tool::FACTS, outcomes: ask.tool::OUTCOMES, columns: LogImport.columns(ask), defaults: ask.defaults }
    }
  end

  def evaluate
    settings = Settings.parse(@ask, body["settings"] || {})
    log = body["log"]
    raise InvalidInput, "The log must be text." unless log.nil? || log.is_a?(String)

    opened = body["opened"]
    raise InvalidInput, "The opened rule must be text." unless opened.nil? || opened == true || opened.is_a?(String)

    answer = -> { Evaluation.new(@ask, settings, opened:).to_h }
    render json: log ? ONE_LOG.synchronize { WorkItem.with_log(LogImport.new(@ask, log).rows, &answer) } : answer.call
  end

  # One new case: the message is read first, then the same rule as in the replay decides.
  def read
    message = body["message"].to_s.strip
    raise InvalidInput, "Write the message first." if message.empty?
    raise InvalidInput, "The message is longer than 1,000 characters." if message.length > 1_000

    settings = Settings.parse(@ask, body["settings"] || {})
    given = body["facts"]
    facts = Facts.parse(@ask, given.is_a?(Hash) ? given : {})
    reading = MessageReader.new(@ask).read(message)
    tool = @ask.tool.new(stops_on: settings.stops, limit: settings.limit)
    decision = tool.decide(message, facts, wants_more: reading.more)
    render json: { reading: reading.to_h, action: decision.action, reason: decision.reason, stop: decision.stop,
                   more_stop_on: settings.stops.include?("more") }
  end

  def log
    response.headers["Cache-Control"] = "private, no-store"
    send_data LogImport.export(@ask), type: "text/csv; charset=utf-8", filename: "#{@ask.id}-log.csv"
  end

  private

  def body = @body ||= request.request_parameters

  def find_ask
    @ask = Ask.find(params[:id])
    render json: { error: "There is no such request." }, status: :not_found unless @ask
  end

  def refuse(error) = render(json: { error: error.message }, status: :unprocessable_entity)
end
