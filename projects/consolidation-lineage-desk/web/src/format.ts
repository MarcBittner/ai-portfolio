export const amount = (value: string) =>
  Number(value).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

export const changedKey = (month: string, account: string) => `${month}|${account}`;
