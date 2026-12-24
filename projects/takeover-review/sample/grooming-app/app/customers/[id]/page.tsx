import { notFound, redirect } from "next/navigation";
import { PetCard } from "@/components/pet-card";
import { sql } from "@/lib/db";
import { getSession } from "@/lib/session";
import type { Customer, Pet } from "@/lib/types";

export default async function CustomerPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const session = await getSession();
  if (!session) redirect("/login");
  const [customer] = await sql<Customer[]>`
    select id, full_name, email, phone from customers where id = ${id} and salon_id = ${session.salonId}`;
  if (!customer) notFound();
  const pets = await sql<Pet[]>`
    select p.* from pets p join customers c on c.id = p.customer_id
    where p.customer_id = ${id} and c.salon_id = ${session.salonId} order by p.name`;
  return (
    <>
      <h1>{customer.full_name}</h1>
      {pets.map((pet) => (
        <PetCard key={pet.id} pet={pet} />
      ))}
    </>
  );
}
