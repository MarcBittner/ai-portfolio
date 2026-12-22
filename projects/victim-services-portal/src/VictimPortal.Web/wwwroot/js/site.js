$(function () {
  $("#claim-form").on("submit", function (event) {
    event.preventDefault();
    var form = $(this);
    var button = form.find("button").prop("disabled", true);
    $.post(form.attr("action"), form.serialize())
      .done(function (html) {
        $("#activity").html(html);
        if (!$("#activity .alert-danger").length) form.find("#amount, #expensetype").val("");
      })
      .fail(function () { window.location.reload(); })
      .always(function () { button.prop("disabled", false); });
  });
});
