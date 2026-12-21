import { listPolicies } from "@/lib/purchase";
import { store, verifyAuditChain } from "@/lib/store";
import { NO_STORE } from "@/lib/http";

export const dynamic = "force-dynamic";

export function GET() {
  const s = store();
  return Response.json({ policies: listPolicies(), auditEvents: s.audit.length, auditChainVerified: verifyAuditChain(s.audit) }, { headers: NO_STORE });
}
