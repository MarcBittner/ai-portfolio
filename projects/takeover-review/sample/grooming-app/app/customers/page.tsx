import { CustomerList } from "@/components/customer-list";
import { CustomerSearch } from "@/components/customer-search";

export default function CustomersPage() {
  return (
    <>
      <h1>Customers</h1>
      <CustomerSearch />
      <CustomerList />
    </>
  );
}
