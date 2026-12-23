$(function () {
  $(document).on('submit', 'form[data-post]', function (event) {
    event.preventDefault();
    var $form = $(this);
    var data = {};
    $.each($form.serializeArray(), function (_, field) { data[field.name] = field.value; });
    $form.find('button').prop('disabled', true);
    $('#message').prop('hidden', true);

    $.ajax({ url: $form.data('post'), method: 'POST', contentType: 'application/json', data: JSON.stringify(data), dataType: 'html' })
      .done(function (html) {
        $('#board').html(html);
        $form.find('input[name=title]').val('');
      })
      .fail(function (xhr) {
        var error = 'The server did not answer. Try again.';
        try { error = JSON.parse(xhr.responseText).error || error; } catch (e) {}
        $('#message').text(error).prop('hidden', false)[0].scrollIntoView({ block: 'center' });
      })
      .always(function () { $form.find('button').prop('disabled', false); });
  });
});
