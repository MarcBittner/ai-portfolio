import { groupFor } from "./groups";
import { quote } from "./price";

const phone = (i: number) => ({ browserId: "phone-" + i, accountId: "account-" + i });
const laptop = (i: number) => ({ browserId: "laptop-" + i, accountId: "account-" + i });
const ids = Array.from({ length: 200 }, (_, i) => i);

check("A signed-in patient is in the same test group on phone and laptop", () => {
  const moved = ids.filter((i) => groupFor("any-test", phone(i)) !== groupFor("any-test", laptop(i)));
  if (moved.length) fail(`${moved.length} of 200 patients change group with the device.`);
});

check("A signed-in patient sees one price on phone and laptop", () => {
  const moved = ids.filter((i) => quote(phone(i)) !== quote(laptop(i)));
  if (moved.length) fail(`${moved.length} of 200 patients see another price on their second device.`);
});
