export async function copy(text: string, say: (t: string) => void, done: string) {
  try {
    await navigator.clipboard.writeText(text);
    say(done);
  } catch {
    say('This browser does not allow copying. Select the text and copy it by hand.');
  }
}
