import { PetPhotos } from "./pet-photos";
import type { Pet } from "@/lib/types";

export function PetCard({ pet }: { pet: Pet }) {
  return (
    <section>
      <h2>{pet.name}</h2>
      <p>
        {pet.species}, {pet.weight_kg ?? "?"} kg
      </p>
      <PetPhotos petId={pet.id} />
    </section>
  );
}
