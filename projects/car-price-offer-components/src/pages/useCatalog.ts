import { useQuery } from "@apollo/client";
import { CATALOG } from "../client/queries";
import type { Area, Program, Vehicle } from "../shared/types";

export interface Catalog { vehicles: Vehicle[]; areas: Area[]; programs: Program[]; dealers: { id: string; name: string }[] }
export const useCatalog = () => useQuery<Catalog>(CATALOG);
