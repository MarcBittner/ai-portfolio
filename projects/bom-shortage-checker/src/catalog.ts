// All parts, makers, suppliers and numbers are invented.
export type Category = "resistor" | "capacitor" | "regulator" | "mcu" | "led" | "crystal" | "connector";
export type Lifecycle = "active" | "nrnd" | "eol";

export interface Part {
  id: string;
  mpn: string;
  maker: string;
  category: Category;
  pkg: string;
  value: number | null;
  voltage: number | null;
  tolerance: number | null;
  pinout: string | null;
  lifecycle: Lifecycle;
  description: string;
}

export interface Offer {
  partId: string;
  supplier: string;
  sku: string;
  stock: number;
  price: number;
  restockDays: number;
}

function part(
  id: string, mpn: string, maker: string, category: Category, pkg: string,
  spec: { value?: number; voltage?: number; tolerance?: number; pinout?: string; lifecycle?: Lifecycle },
  description: string,
): Part {
  return {
    id, mpn, maker, category, pkg, description,
    value: spec.value ?? null,
    voltage: spec.voltage ?? null,
    tolerance: spec.tolerance ?? null,
    pinout: spec.pinout ?? null,
    lifecycle: spec.lifecycle ?? "active",
  };
}

export const PARTS: Part[] = [
  part("r10k-a", "NF-R0402-1002F", "Northfield Passive", "resistor", "0402", { value: 10e3, tolerance: 1 }, "Resistor 10k 1% 0402"),
  part("r10k-b", "BP-RC0402F10K", "Bluepeak", "resistor", "0402", { value: 10e3, tolerance: 1 }, "Resistor 10k 1% 0402"),
  part("r10k-5", "BP-RC0402J10K", "Bluepeak", "resistor", "0402", { value: 10e3, tolerance: 5 }, "Resistor 10k 5% 0402"),
  part("r4k7", "NF-R0402-4701F", "Northfield Passive", "resistor", "0402", { value: 4.7e3, tolerance: 1 }, "Resistor 4.7k 1% 0402"),
  part("c100n-16", "NF-C0402-104K16", "Northfield Passive", "capacitor", "0402", { value: 100e-9, voltage: 16, tolerance: 10 }, "Capacitor 100nF 16V X7R 0402"),
  part("c100n-6", "NF-C0402-104K6", "Northfield Passive", "capacitor", "0402", { value: 100e-9, voltage: 6.3, tolerance: 10 }, "Capacitor 100nF 6.3V X5R 0402"),
  part("c100n-25", "BP-CC0402-104-25", "Bluepeak", "capacitor", "0402", { value: 100e-9, voltage: 25, tolerance: 10 }, "Capacitor 100nF 25V X7R 0402"),
  part("c100n-0603", "BP-CC0603-104-50", "Bluepeak", "capacitor", "0603", { value: 100e-9, voltage: 50, tolerance: 10 }, "Capacitor 100nF 50V X7R 0603"),
  part("c10u", "NF-C0805-106K25", "Northfield Passive", "capacitor", "0805", { value: 10e-6, voltage: 25, tolerance: 10 }, "Capacitor 10uF 25V X5R 0805"),
  part("ldo-ks", "KS7333-33T", "Kestrel Semi", "regulator", "SOT-23-5", { voltage: 3.3, pinout: "LDO5-A" }, "LDO regulator 3.3V 300mA SOT-23-5"),
  part("ldo-ad", "AM1117L-3V3", "Ardent Micro", "regulator", "SOT-23-5", { voltage: 3.3, pinout: "LDO5-A" }, "LDO regulator 3.3V 500mA SOT-23-5"),
  part("ldo-18", "KS7333-18T", "Kestrel Semi", "regulator", "SOT-23-5", { voltage: 1.8, pinout: "LDO5-A" }, "LDO regulator 1.8V 300mA SOT-23-5"),
  part("ldo-223", "AM1117-3V3", "Ardent Micro", "regulator", "SOT-223", { voltage: 3.3, pinout: "LDO3-B" }, "LDO regulator 3.3V 1A SOT-223"),
  part("mcu", "AM32F103C8", "Ardent Micro", "mcu", "LQFP-48", { pinout: "AM32-48", lifecycle: "nrnd" }, "32-bit microcontroller 64KB flash LQFP-48"),
  part("mcu-new", "AM32G103C8", "Ardent Micro", "mcu", "LQFP-48", { pinout: "AM32-48" }, "32-bit microcontroller 128KB flash LQFP-48"),
  part("led-g", "BP-LED0603G", "Bluepeak", "led", "0603", {}, "LED green 0603 indicator"),
  part("xtal", "KS-XT8M-3225", "Kestrel Semi", "crystal", "3225", { value: 8e6 }, "Crystal 8MHz 3.2x2.5mm"),
  part("usbc", "AM-USBC16-SMT", "Ardent Micro", "connector", "SMT-16", {}, "USB-C receptacle 16 pin surface mount"),
  part("usbmicro", "AM-USBMB5-SMT", "Ardent Micro", "connector", "SMT-5", {}, "Micro-USB receptacle 5 pin surface mount"),
  part("batt", "BP-JST2-RA", "Bluepeak", "connector", "TH-2", {}, "Battery connector 2 pin right angle"),
];

const offer = (partId: string, supplier: string, sku: string, stock: number, price: number, restockDays: number): Offer =>
  ({ partId, supplier, sku, stock, price, restockDays });

export const OFFERS: Offer[] = [
  offer("r10k-a", "Partshed", "PS-100231", 40000, 0.002, 14),
  offer("r10k-a", "Voltmart", "VM-R10K-04", 12000, 0.003, 7),
  offer("r10k-b", "Reelhouse", "RH-55102", 90000, 0.0015, 21),
  offer("r10k-5", "Voltmart", "VM-R10K-J", 30000, 0.001, 7),
  offer("r4k7", "Partshed", "PS-100247", 8000, 0.002, 14),
  offer("r4k7", "Reelhouse", "RH-55147", 5000, 0.0018, 21),
  offer("c100n-16", "Partshed", "PS-220104", 900, 0.008, 70),
  offer("c100n-16", "Voltmart", "VM-C104-16", 600, 0.011, 56),
  offer("c100n-6", "Partshed", "PS-220106", 50000, 0.004, 14),
  offer("c100n-25", "Reelhouse", "RH-77104", 22000, 0.009, 14),
  offer("c100n-0603", "Voltmart", "VM-C104-50", 31000, 0.007, 7),
  offer("c10u", "Partshed", "PS-220610", 2600, 0.04, 28),
  offer("c10u", "Reelhouse", "RH-77610", 1500, 0.035, 35),
  offer("ldo-ks", "Voltmart", "VM-KS7333", 180, 0.21, 84),
  offer("ldo-ad", "Partshed", "PS-AM1117L", 2400, 0.24, 21),
  offer("ldo-18", "Voltmart", "VM-KS7318", 3000, 0.21, 14),
  offer("ldo-223", "Reelhouse", "RH-1117", 8000, 0.12, 14),
  offer("mcu", "Partshed", "PS-AM32F103", 350, 2.1, 112),
  offer("mcu", "Reelhouse", "RH-F103C8", 120, 2.45, 98),
  offer("mcu-new", "Voltmart", "VM-AM32G103", 1400, 1.95, 35),
  offer("led-g", "Partshed", "PS-LED-G", 7000, 0.03, 14),
  offer("led-g", "Voltmart", "VM-LEDG06", 4000, 0.035, 7),
  offer("xtal", "Reelhouse", "RH-XT8", 2100, 0.18, 42),
  offer("usbc", "Voltmart", "VM-USBC16", 760, 0.38, 30),
  offer("usbc", "Partshed", "PS-USBC16", 90, 0.41, 45),
  offer("usbmicro", "Reelhouse", "RH-MICROB", 5200, 0.16, 21),
  offer("batt", "Partshed", "PS-JST2", 3100, 0.11, 21),
];

export const SAMPLE_BOM = `ref, qty, part as written
C1-C4, 4, nf-c0402-104k16
C5 C6, 2, 10uF 25V 0805 ceramic cap
R1-R6, 6, NF-R0402-1002F-TR
R7 R8, 2, RH-55147
U1, 1, KS7333-33T
U2, 1, AM32F103C8
Y1, 1, KS XT8M 3225
D1, 1, green indicator light, 0603
J1, 1, the usb type c socket for charging
C7, 1, NF-C0402-104K1`;
