import { addService, renameService } from "@/app/actions/services";

export function ServiceForm() {
  return (
    <>
      <form action={addService}>
        <input name="name" placeholder="Full groom" />
        <input name="minutes" type="number" defaultValue={60} />
        <button>Add service</button>
      </form>
      <form action={renameService}>
        <input name="id" placeholder="Service id" />
        <input name="name" placeholder="New name" />
        <button>Rename</button>
      </form>
    </>
  );
}
