class PagesController < ApplicationController
  def changelog; end

  def reset
    Demo.reset!
    redirect_to root_path, notice: "Demo data reset to the seed."
  end
end
