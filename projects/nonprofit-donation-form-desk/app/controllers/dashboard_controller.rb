class DashboardController < ApplicationController
  def show
    @totals = Campaign.left_joins(:donations).group("campaigns.id").order("campaigns.id").pluck(
      "campaigns.name", "campaigns.goal_cents",
      Arel.sql("COALESCE(SUM(donations.amount_cents) FILTER (WHERE donations.status = 'succeeded'), 0)"),
      Arel.sql("COUNT(DISTINCT donations.supporter_id) FILTER (WHERE donations.status = 'succeeded')")
    )
    @run = QueryReport.joined
    @mode = "joined"
  end

  def queries
    @mode = params[:mode] == "naive" ? "naive" : "joined"
    @run = QueryReport.public_send(@mode)
    render partial: "dashboard/queries"
  end

  def reset
    DemoData.reset!
    redirect_to root_path, notice: "Demo data reset.", status: :see_other
  end
end
