export interface Case {
  message: string;
  give: string | null;
  take: string | null;
}

const c = (message: string, give: string | null, take: string | null): Case => ({
  message,
  give: give && `2027-01-${give}`,
  take: take && `2027-01-${take}`,
});

export const CASES: Case[] = [
  c("Can you take Noor on Friday the 8th? I have a work trip. I can do the 13th instead.", "08", "13"),
  c("I can take her Wednesday the 13th if you cover Friday the 8th.", "08", "13"),
  c("You were late on Tuesday the 5th again. Anyway can you have her Monday the 11th? I'll take the 14th.", "11", "14"),
  c("Swap Jan 12 for Jan 15?", "12", "15"),
  c("I'm on call next Monday, could you take her?", "18", null),
  c("Could you do 1/19? In exchange I'll have her 1/21.", "19", "21"),
  c("I'll take her on the 20th. Can you do the 18th for me?", "18", "20"),
  c("My surgery got moved to Tuesday the 12th. Can you cover? Happy to take the 27th.", "12", "27"),
  c("Last week you cancelled on the 1st, as usual. I need you to take Friday the 22nd.", "22", null),
  c("Would you trade January 25 for January 28?", "25", "28"),
  c("I can't do the 26th, my shift changed. Let me have her the 29th instead.", "26", "29"),
  c("Grandma's party is Saturday the 16th and I'd love Noor there. Can you have her the 9th instead?", "09", "16"),
  c("Can you keep Noor on 1/11? I have a conference.", "11", null),
  c("You never answer. Can you take the 19th and I will take the 22nd? Wait, not the 22nd, the 20th.", "19", "20"),
  c("Could you cover the 12th? I'll do the 21st.", "12", "21"),
  c("I have overtime on Friday. Can you have her?", "08", null),
  c("The car is in the shop, can you pick up the 25th and I'll have her the 28th?", "25", "28"),
  c("Please take her Jan 26. I can keep her Jan 30.", "26", "30"),
  c("Can you have Noor Monday the 25th? I could take Thursday the 21st.", "25", "21"),
  c("Since you forgot the 6th, the least you can do is take the 18th.", "18", null),
  c("Would the 13th work for me if you had her the 11th?", "11", "13"),
  c("Friday the 22nd is our reunion for your side, so you keep her then. Can you also take the 19th?", "19", null),
  c("My mom can watch her on the 12th, so no need. But can you do the 26th?", "26", null),
  c("Flight got cancelled. I won't make the 22nd, can you? I'll swap you the 30th.", "22", "30"),
];
