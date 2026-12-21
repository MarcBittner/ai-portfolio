class ToolsController < ApplicationController
  def index
    @tools = Catalog::TOOLS
    @agents = Catalog::AGENTS
  end
end
