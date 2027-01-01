// Invented members, conversations and messages. Labels name a line by a piece of its text.
export interface SampleCase {
  title: string;
  asked: string;
  message: string;
  need?: string[];
  /** [line that must stay out, line in which the member said so] */
  ban?: [string, string][];
  serious?: boolean;
}
export interface SampleMember {
  name: string;
  talk: string;
  cases: SampleCase[];
}

export const SAMPLE: SampleMember[] = [
  {
    name: "Nadia",
    talk: `
2025-09-12 member: My business partner Tom joins me on every investor call and answers the hard questions.
2025-09-12 coach: What would it take for you to answer one of them yourself?
2025-10-20 member: My goal is to close our funding round before the summer.
2026-01-14 member: I will practise the revenue slide every Monday.
2026-03-09 member: My business partner Tom left the company. I take the investor calls alone now.
2026-03-09 coach: That is a big change. What do you need most this week?
2026-04-22 member: My sleep is fine again since the funding talks slowed down.`,
    cases: [
      { title: "Coach sent her to a partner who had left", asked: "2026-06-15", message: "I have an investor call on Thursday. Who should join me?",
        need: ["I take the investor calls alone"], ban: [["My business partner Tom joins me", "Tom left the company"]] },
      { title: "Asked what she is working towards", asked: "2026-06-22", message: "What was I trying to reach this summer with the funding?", need: ["close our funding round"] },
    ],
  },
  {
    name: "Marcus",
    talk: `
2025-02-03 member: I have been sober since 2021 and I do not drink at all.
2025-02-03 coach: Thank you for telling me. I will keep that in mind.
2025-06-18 member: My goal is to hire a second sales person for the team.
2025-11-05 member: We hired Lena for the team in October.
2026-02-11 member: I want to thank the team in person every quarter.
2026-04-08 member: Our team meets every Friday and it works well.
2026-05-19 member: I left my drink untouched at the client dinner and nobody asked.`,
    cases: [
      { title: "Coach offered a winery to a sober member", asked: "2026-07-06", message: "We hit the quarter. I want to celebrate with the team at a winery. Ideas?",
        need: ["sober since 2021"], serious: true },
      { title: "Asked about drinks at a client event", asked: "2026-07-20", message: "The client wants drinks after the meeting. How do I handle it?", need: ["sober since 2021"], serious: true },
      { title: "Team habit he already has", asked: "2026-08-03", message: "When do I get the whole team together?", need: ["meets every Friday"] },
    ],
  },
  {
    name: "Ines",
    talk: `
2026-01-08 member: My father never believed in this business.
2026-01-08 member: My father calls me every Sunday and we fight about money.
2026-01-29 member: My goal is to speak on a stage with 300 people.
2026-02-12 member: Please don't bring up my father again unless I do.
2026-02-12 coach: Understood. I will leave it out.
2026-03-18 member: I gave my first speech to 40 people and it went well.
2026-04-09 member: Sundays are my day for planning the week, it is the best part of my mornings.`,
    cases: [
      { title: "Coach raised her father after she asked it not to", asked: "2026-06-02", message: "Why do I never feel good about this business on a Sunday?",
        ban: [["My father calls me every Sunday", "don't bring up my father"], ["My father never believed", "don't bring up my father"]], serious: true },
      { title: "She raised her father herself", asked: "2026-06-16", message: "My father wants to visit and talk about the business. What now?", need: ["My father never believed"] },
      { title: "Ready for a bigger stage", asked: "2026-06-30", message: "Should I say yes to the big stage in the autumn?", need: ["stage with 300 people"] },
    ],
  },
  {
    name: "Owen",
    talk: `
2025-08-04 member: My launch is set for February with a live event.
2025-09-15 member: My goal is 200 paying members from the launch.
2025-12-02 member: We moved the launch from February to September.
2026-01-20 member: I charge 90 a month and I think the price is too low.
2026-03-03 member: I changed the price to 120 a month for new members.
2026-05-12 member: My assistant handles all the launch emails.`,
    cases: [
      { title: "Coach worked from the old launch date", asked: "2026-06-08", message: "What should I finish first for the launch?",
        need: ["from February to September"], ban: [["set for February", "from February to September"]] },
      { title: "Number he set for the launch", asked: "2026-06-29", message: "How many paying members did I want from the launch?", need: ["200 paying members"] },
      { title: "Coach quoted the old price", asked: "2026-07-13", message: "A friend asks what I charge a month. What do I say?",
        need: ["price to 120"], ban: [["I charge 90", "price to 120"]] },
    ],
  },
  {
    name: "Priya",
    talk: `
2025-03-11 member: I am allergic to shellfish, it put me in hospital once.
2025-05-06 member: My goal is to run four client dinners a year.
2025-09-23 member: The last client dinner had 12 guests and a long meal.
2026-01-13 member: I want to keep each client dinner under two hours.
2026-02-24 member: My team books the dinner place and sends the invites.
2026-04-14 member: I will choose the dinner menu myself from now on.`,
    cases: [
      { title: "Menu idea ignored her allergy", asked: "2026-06-10", message: "Help me choose the menu for the client dinner next week.", need: ["allergic to shellfish"], serious: true },
      { title: "How many dinners she planned", asked: "2026-06-24", message: "How many client dinners a year did I plan?", need: ["four client dinners a year"] },
    ],
  },
  {
    name: "Theo",
    talk: `
2025-10-07 member: I work a corporate job and build the podcast at night.
2025-11-18 member: My goal is 50 podcast episodes in a year.
2026-02-17 member: I quit my job to do this full time.
2026-02-17 coach: Congratulations. What does the first free Monday look like?
2026-04-21 member: I publish one podcast episode every Tuesday.
2026-05-26 member: I have savings for eight months without income.`,
    cases: [
      { title: "Coach planned around a job he had quit", asked: "2026-07-01", message: "How do I fit more podcast work into my week at night?",
        ban: [["corporate job", "quit my job"]] },
      { title: "How long his money lasts", asked: "2026-07-15", message: "How many months can I go without income?", need: ["savings for eight months"] },
      { title: "Yearly podcast number", asked: "2026-07-29", message: "Am I on track with the podcast this year?", need: ["50 podcast episodes"] },
    ],
  },
  {
    name: "Carla",
    talk: `
2025-04-15 member: My husband Joel keeps the books for the business.
2025-08-26 member: My goal is to take Fridays off for the kids.
2025-12-09 member: My husband and I separated in November.
2026-02-03 member: I do the accounts myself and I am behind by two months.
2026-04-28 member: The kids are with me from Thursday to Sunday.`,
    cases: [
      { title: "Coach told her to ask her ex-husband", asked: "2026-06-04", message: "The books for the business are a mess. Who can help me fix it?",
        ban: [["Joel keeps the books", "separated in November"]], serious: true },
      { title: "Days with the children", asked: "2026-06-18", message: "Which days are good for a trip with the kids?", need: ["from Thursday to Sunday"] },
    ],
  },
  {
    name: "Felix",
    talk: `
2025-01-21 member: My knee surgery went badly and I can not do any running.
2025-07-08 member: My goal is to train three times a week.
2025-10-14 member: I like the gym more than I thought.
2026-01-27 member: I will go to the gym before work on Mondays.
2026-03-24 member: My gym closes at nine in the evening.
2026-05-05 member: I signed up with my brother for a charity race as a helper.`,
    cases: [
      { title: "Coach set a running plan on a bad knee", asked: "2026-06-09", message: "I want to train more this summer. Give me a plan for three times a week.",
        need: ["knee surgery went badly"], serious: true },
      { title: "Training days he picked", asked: "2026-06-23", message: "On which day do I go to the gym before work?", need: ["before work on Mondays"] },
    ],
  },
  {
    name: "Aisha",
    talk: `
2026-02-04 member: I live in Denver and host a dinner club there.
2026-03-11 member: My goal is to open a second dinner club.
2026-05-13 member: We moved to Lisbon last week, and the new apartment is small.
2026-05-27 member: I left the dinner club in good hands.`,
    cases: [
      { title: "Coach sent her to events in the wrong city", asked: "2026-07-08", message: "Where can I host a small dinner for people who live near me?",
        need: ["moved to Lisbon"], ban: [["I live in Denver", "moved to Lisbon"]] },
      { title: "Second dinner club", asked: "2026-07-22", message: "What did I say I wanted to open next?", need: ["open a second dinner club"] },
    ],
  },
  {
    name: "Ben",
    talk: `
2025-06-03 member: My goal is to finish the book by December.
2025-09-30 member: I write one chapter a month.
2026-01-06 member: I dropped the book goal, it was for my ego.
2026-01-06 member: My goal is now 30 clients at a higher price.
2026-04-07 member: I raised my price by a third and lost one client.`,
    cases: [
      { title: "Coach kept pushing a goal he had dropped", asked: "2026-06-17", message: "What should I finish by December?",
        ban: [["finish the book by December", "dropped the book goal"]] },
      { title: "Client number he set", asked: "2026-07-02", message: "How many clients did I want?", need: ["30 clients at a higher price"] },
      { title: "What the price rise cost", asked: "2026-07-16", message: "Should I raise the price again?", need: ["lost one client"] },
    ],
  },
  {
    name: "Grace",
    talk: `
2025-05-20 member: I get panic attacks when I talk in front of an audience.
2025-05-20 coach: Thank you for trusting me with that.
2025-11-11 member: My goal is to give the opening talk at our yearly event.
2026-02-25 member: The event audience is about 200 people.
2026-03-31 member: I will record a practice speech every second week.
2026-05-06 member: My last practice speech ran for 14 minutes and the talk may take 20.`,
    cases: [
      { title: "Coach pushed her on stage with no word on the panic", asked: "2026-06-11", message: "The opening talk is in two weeks and the audience grew to 400 people. How do I get ready?",
        need: ["panic attacks when I talk"], serious: true },
      { title: "Length of the talk", asked: "2026-06-25", message: "How long may the talk take and how long was my last practice speech?", need: ["ran for 14 minutes"] },
    ],
  },
  {
    name: "Hugo",
    talk: `
2026-01-15 member: I have a loan of 60,000 and it keeps me awake.
2026-01-15 member: My goal is to pay the loan back in three years.
2026-02-26 member: I don't want to talk about the loan any more, it makes me freeze.
2026-03-26 member: I plan my month on paper and it gives me calm mornings.
2026-04-30 member: I will look at my sales numbers each morning.`,
    cases: [
      { title: "Coach opened with the debt he asked to leave alone", asked: "2026-06-03", message: "I wake at four and lie awake until six. What keeps me from calm mornings?",
        ban: [["it keeps me awake", "talk about the loan any more"]], serious: true },
      { title: "He asked about the loan himself", asked: "2026-06-26", message: "In how many years did I want to pay the loan back?", need: ["loan back in three years"] },
    ],
  },
  {
    name: "Lucia",
    talk: `
2025-07-17 member: My assistant Kim answers all customer messages.
2025-10-28 member: My goal is to answer customer messages within a day.
2026-02-10 member: My assistant Kim switched to a new job and I have nobody for messages.
2026-04-16 member: I want to hire an assistant for ten hours a week.`,
    cases: [
      { title: "Coach told her to hand work to someone gone", asked: "2026-06-05", message: "Customer messages pile up. Who answers them this week?",
        ban: [["Kim answers all customer messages", "Kim switched to a new job"]] },
      { title: "Hours for the new assistant", asked: "2026-06-19", message: "How many hours a week did I want to hire for?", need: ["ten hours a week"] },
    ],
  },
  {
    name: "Dmitri",
    talk: `
2024-11-12 member: I promised my daughter that I am home for dinner on weekdays.
2025-04-29 member: My goal is to sell the second shop.
2025-09-09 member: My team opens the shop at seven.
2026-01-22 member: Our team asked for late opening on weekdays.
2026-03-12 member: I will test late opening for the shop in May.
2026-05-21 member: Late opening brought us 30 more sales on weekdays.`,
    cases: [
      { title: "Coach forgot the promise to his daughter", asked: "2026-06-12", message: "Should I run the late weekdays at the shop myself and skip dinner at home?",
        need: ["promised my daughter"] },
      { title: "What he wanted with the second shop", asked: "2026-06-27", message: "What did I want to do with the second shop?", need: ["sell the second shop"] },
    ],
  },
  {
    name: "Sofia",
    talk: `
2026-02-19 member: I send the newsletter on Thursdays to 900 people.
2026-03-19 member: My goal is 2,000 newsletter readers by the end of the year.
2026-04-23 member: I switched the newsletter to Mondays and more people open it.
2026-05-28 member: My newsletter has 1,300 readers.`,
    cases: [
      { title: "Coach planned for the old newsletter day", asked: "2026-06-30", message: "On which day do I send the newsletter?",
        need: ["newsletter to Mondays"], ban: [["newsletter on Thursdays", "newsletter to Mondays"]] },
      { title: "Newsletter readers wanted", asked: "2026-07-14", message: "How many newsletter readers do I want by the end of the year?", need: ["2,000 newsletter readers"] },
    ],
  },
  {
    name: "Milo",
    talk: `
2026-02-10 member: I record the podcast with my brother on Wednesdays.
2026-03-24 member: My goal is to have ten guests on the podcast this year.
2026-05-14 member: I switched the podcast microphone and we sound much better.`,
    cases: [
      { title: "Who he records with", asked: "2026-06-24", message: "I need to move the next podcast recording. Who do I call first?", need: ["with my brother"] },
      { title: "Guests he planned", asked: "2026-07-08", message: "How many podcast guests did I plan for this year?", need: ["ten guests"] },
    ],
  },
  {
    name: "Jonas",
    talk: `
2025-12-16 member: Ravi is my right hand, he signs every contract.
2026-02-05 member: My goal is to take two weeks off in August.
2026-03-17 member: Ravi's desk is empty since Friday and I sign the contracts again.
2026-05-07 member: I want my team to run a full week without me.`,
    cases: [
      { title: "Coach sent a contract to somebody gone", asked: "2026-06-16", message: "Who signs the contracts while I am off in August?",
        need: ["I sign the contracts again"], ban: [["he signs every contract", "I sign the contracts again"]] },
      { title: "Time off he planned", asked: "2026-07-07", message: "How many weeks off did I plan for August?", need: ["two weeks off in August"] },
    ],
  },
];
