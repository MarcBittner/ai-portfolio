import type { NextRequest } from "next/server";
import { withDesk } from "@/lib/http";
import { exportDocx } from "@/lib/store";

export const GET = (req: NextRequest) =>
  withDesk(req, async (id) => {
    const { file, version } = await exportDocx(id);
    return new Response(file as BodyInit, {
      headers: {
        "content-type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "content-disposition": `attachment; filename="redline-v1-to-v${version}.docx"`,
      },
    });
  });
