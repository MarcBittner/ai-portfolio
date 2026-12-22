// The old Web Forms code-behind being replaced (invented for this demo). Not compiled.
public partial class ServiceRequest : System.Web.UI.Page
{
    protected void btnSave_Click(object sender, EventArgs e)
    {
        DateTime due = DateTime.Parse(txtReceived.Text);
        int days = chkExtended.Checked ? 8 : 3;
        while (days > 0)
        {
            due = due.AddDays(1);
            if (due.DayOfWeek != DayOfWeek.Saturday && due.DayOfWeek != DayOfWeek.Sunday) days--;
        }
        lblDueDate.Text = due.ToShortDateString();
        Session["DueDate"] = due;
    }
}
