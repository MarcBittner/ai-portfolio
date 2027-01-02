<?php
$videoDir = '/videos';
$allowed = ['mp4', 'mov'];
$message = '';

if ($_SERVER['REQUEST_METHOD'] === 'POST' && isset($_FILES['video'])) {
    $file = $_FILES['video'];
    $type = strtolower(pathinfo($file['name'], PATHINFO_EXTENSION));
    if ($file['error'] !== UPLOAD_ERR_OK) {
        $message = 'Something went wrong. Please try again.';
    } elseif (!in_array($type, $allowed, true)) {
        $message = 'Please choose a video file.';
    } else {
        move_uploaded_file($file['tmp_name'], $videoDir . '/' . bin2hex(random_bytes(8)) . '.' . $type);
        header('Location: /upload?done=1');
        exit;
    }
}
?>
<!doctype html>
<title>Send a video</title>
<p><?= htmlspecialchars($message) ?></p>
<form method="post" enctype="multipart/form-data">
  <input name="title" placeholder="Title">
  <input type="file" name="video" accept="video/*">
  <button>Send</button>
</form>
