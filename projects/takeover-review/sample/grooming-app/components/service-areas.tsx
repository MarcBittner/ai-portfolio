"use client";

import { useEffect, useState } from "react";
import { supabase } from "@/lib/browser-client";

export function ServiceAreas() {
  const [areas, setAreas] = useState<{ postcode: string; city: string }[]>([]);

  useEffect(() => {
    supabase
      .from("service_areas")
      .select("postcode, city")
      .then(({ data }) => setAreas(data ?? []));
  }, []);

  return <p>{areas.map((area) => `${area.postcode} ${area.city}`).join(", ")}</p>;
}
