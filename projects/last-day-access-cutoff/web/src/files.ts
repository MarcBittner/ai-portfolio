export function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

const MAX_BYTES = 1_000_000;

export async function readFile(input: HTMLInputElement): Promise<string> {
  const file = input.files?.[0];
  input.value = "";
  if (!file) return "";
  if (file.size > MAX_BYTES) throw new Error("The file is larger than 1 MB.");
  return file.text();
}
