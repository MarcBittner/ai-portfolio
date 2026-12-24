"use client";

import { useEffect, useState } from "react";
import { supabase } from "@/lib/browser-client";

type Photo = { id: string; url: string; caption: string | null };

export function PetPhotos({ petId }: { petId: string }) {
  const [photos, setPhotos] = useState<Photo[]>([]);

  useEffect(() => {
    supabase
      .from("pet_photos")
      .select("id, url, caption")
      .eq("pet_id", petId)
      .then(({ data }) => setPhotos(data ?? []));
  }, [petId]);

  return photos.map((photo) => <img key={photo.id} src={photo.url} alt={photo.caption ?? ""} />);
}
