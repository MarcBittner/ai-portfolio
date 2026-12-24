import { ServiceForm } from "@/components/service-form";
import { ServiceAreas } from "@/components/service-areas";

export default function SettingsPage() {
  return (
    <>
      <h1>Settings</h1>
      <ServiceForm />
      <ServiceAreas />
    </>
  );
}
