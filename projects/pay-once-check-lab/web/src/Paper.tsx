import { amountInWords, money } from "./money";

type Props = { payer: string; payee: string; cents: number; memo: string; no: string; stamp?: string; tone?: string };

export function Paper({ payer, payee, cents, memo, no, stamp, tone = "" }: Props) {
  return (
    <div className="paper" aria-label={`Check from ${payer} to ${payee} for ${money(cents)}`} role="img">
      <div className="p-top"><b>{payer}</b><span>No. {no}</span></div>
      <div className="p-line"><small>Pay to the order of</small><span className="hand">{payee}</span><span className="p-amount">{money(cents)}</span></div>
      <div className="p-line"><span className="hand small">{amountInWords(cents)}</span><small>dollars</small></div>
      <div className="p-line p-memo"><small>Memo</small><span className="hand small">{memo || " "}</span></div>
      {stamp && <div className={`stamp ${tone}`}>{stamp}</div>}
    </div>
  );
}
