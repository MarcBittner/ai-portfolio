class ApplicationController < ActionController::Base
  rescue_from ActiveRecord::RecordNotFound do
    redirect_to root_path, notice: "That item is gone. The demo may have been reset."
  end
end
