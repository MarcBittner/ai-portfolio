export type VehicleClass =
  | "classic-muscle"
  | "classic-sports"
  | "classic-cruiser"
  | "classic-utility"
  | "modern-sports"
  | "modern-enthusiast";

export type Vehicle = {
  id: string;
  label: string;
  vehicleClass: VehicleClass;
  defaultValue: number;
  defaultAnnualMiles: number;
};

// Synthetic collector-vehicle catalog. No real VINs or owners.
export const VEHICLES: Vehicle[] = [
  { id: "1969-camaro-ss", label: "1969 Chevrolet Camaro SS", vehicleClass: "classic-muscle", defaultValue: 68000, defaultAnnualMiles: 2500 },
  { id: "1994-porsche-911", label: "1994 Porsche 911 Carrera", vehicleClass: "classic-sports", defaultValue: 95000, defaultAnnualMiles: 1500 },
  { id: "1972-type-2-bus", label: "1972 Volkswagen Type 2 Bus", vehicleClass: "classic-utility", defaultValue: 42000, defaultAnnualMiles: 3000 },
  { id: "1957-bel-air", label: "1957 Chevrolet Bel Air", vehicleClass: "classic-cruiser", defaultValue: 55000, defaultAnnualMiles: 1000 },
  { id: "2018-mx-5", label: "2018 Mazda MX-5 Miata", vehicleClass: "modern-sports", defaultValue: 24000, defaultAnnualMiles: 5000 },
  { id: "2021-bronco", label: "2021 Ford Bronco First Edition", vehicleClass: "modern-enthusiast", defaultValue: 62000, defaultAnnualMiles: 6000 },
];

export const BASE_RATE_BPS: Record<VehicleClass, number> = {
  "classic-muscle": 58,
  "classic-sports": 64,
  "classic-cruiser": 49,
  "classic-utility": 52,
  "modern-sports": 86,
  "modern-enthusiast": 74,
};

export function findVehicle(id: string): Vehicle | undefined {
  return VEHICLES.find((v) => v.id === id);
}
