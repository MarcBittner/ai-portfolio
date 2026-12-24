"use client";

import { useState } from "react";
import { supabase } from "@/lib/browser-client";

export function LoginForm() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);

  async function send() {
    const { error } = await supabase.auth.signInWithOtp({ email });
    setSent(!error);
  }

  return sent ? (
    <p>Check your email.</p>
  ) : (
    <>
      <input type="email" value={email} onChange={(event) => setEmail(event.target.value)} />
      <button onClick={send}>Send me a link</button>
    </>
  );
}
