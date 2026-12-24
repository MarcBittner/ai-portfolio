import type { Work } from "./types.js";

export const SAMPLE: Work = {
  request:
    'Hi, this is Dana from Corner Oven Pizza. Our new phone number is 414-555-0142, please fix it everywhere. For the November issue please run the offer "Two large pies for $24 on Tuesdays" instead of the old one. Thanks!',
  listing: { name: "Corner Oven Pizza", phone: "414-555-0117", hours: "Tue-Sun 11am to 9pm", website: "www.corneroven.example", offer: "Free garlic knots with any large pie" },
  changes: { phone: "414-555-0142", offer: "Two large pies for $24 on Tuesdays" },
};
