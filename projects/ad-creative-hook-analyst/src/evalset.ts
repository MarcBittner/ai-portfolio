import type { Tag } from "./taxonomy.ts";

// Lines that are not in the ad data. The last one of several groups is deliberately hard for rules.
export const EVAL_SET: [string, Tag][] = [
  ["Tired of waking up more exhausted than you went to bed?", "problem"],
  ["Struggling to finish your long run in the heat?", "problem"],
  ["I used to dread the second half of every shift.", "problem"],
  ["By mile nine my legs just quit on me.", "problem"],
  ["How many glasses did you drink today?", "question"],
  ["What would you change about your morning?", "question"],
  ["Why does coffee stop working after lunch?", "question"],
  ["Quick one: lemon or watermelon?", "question"],
  ["9,000 runners reordered this last month.", "social_proof"],
  ["Five stars from my very picky dad.", "social_proof"],
  ["Everyone at my studio drinks this now.", "social_proof"],
  ["My trainer wouldn't stop talking about it.", "social_proof"],
  ["Watch what happens when I add it to ice water.", "demo"],
  ["Here's what a full box looks like.", "demo"],
  ["Pour it in and count to three.", "demo"],
  ["One stick, one bottle, no blender, filmed in one take.", "demo"],
  ["Take 20% off everything until Friday.", "offer"],
  ["Use code HYDRATE at checkout.", "offer"],
  ["Last chance to grab the starter kit.", "offer"],
  ["We'll cover your first box.", "offer"],
  ["I started this brand after my third ER visit.", "founder_story"],
  ["We built this because nothing on the shelf worked for us.", "founder_story"],
  ["When we started, we mixed every batch by hand.", "founder_story"],
  ["Two years ago my co-founder and I had one blender.", "founder_story"],
];
