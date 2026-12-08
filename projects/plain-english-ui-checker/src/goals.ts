export interface Goal {
  id: string;
  title: string;
  text: string;
}

export const GOALS: Goal[] = [
  { id: 'cart', title: 'Add to cart and check the total', text: 'Add the Blue Mug to the cart, open the cart, and check that the total is $12.00' },
  { id: 'signin', title: 'Sign in', text: 'Open the sign in page, type "demo@example.test" into the email field, type "demo123" into the password field, submit the form, and check that the page says "Welcome back, Demo"' },
  { id: 'search', title: 'Search', text: 'Search for "tea" and check that 2 products are shown' },
];

export const NEGATIVE: Goal = {
  id: 'wrong-total',
  title: 'Control: wrong expected total must fail',
  text: 'Add the Blue Mug to the cart, open the cart, and check that the total is $99.00',
};
