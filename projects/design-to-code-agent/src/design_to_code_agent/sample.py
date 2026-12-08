SAMPLE_SOURCE = """<Page id="page">
  <Navbar id="nav" brand="Lumen">
    <Button id="nav-login" variant="ghost" size="sm">Log in</Button>
  </Navbar>
  <Hero id="hero">
    <Heading id="hero-title" level={1}>Ship designs your engineers trust</Heading>
    <Text id="hero-sub" tone="muted" size="md">Explore layouts on your real components, then review every change.</Text>
    <Button id="cta" variant="primary" size="md">Get started</Button>
  </Hero>
  <Row id="plans" gap={4}>
    <Card id="plan-free">
      <Heading id="plan-free-name" level={3}>Free</Heading>
      <Text id="plan-free-price">$0 per month</Text>
      <Button id="plan-free-btn" variant="secondary">Choose Free</Button>
    </Card>
    <Card id="plan-pro" tone="accent" elevated>
      <Heading id="plan-pro-name" level={3}>Pro</Heading>
      <Text id="plan-pro-price">$24 per month</Text>
      <Button id="plan-pro-btn" variant="primary">Choose Pro</Button>
    </Card>
    <Card id="plan-team">
      <Heading id="plan-team-name" level={3}>Team</Heading>
      <Text id="plan-team-price">$60 per month</Text>
      <Button id="plan-team-btn" variant="secondary">Choose Team</Button>
    </Card>
  </Row>
  <Card id="checkout" owner="engineering">
    <Heading id="checkout-title" level={2}>Checkout</Heading>
    <Button id="pay" variant="primary" size="lg" owner="engineering">Pay now</Button>
  </Card>
  <Footer id="legal" owner="engineering">
    <Text id="legal-text" size="sm" tone="muted">Terms and privacy apply to every plan.</Text>
  </Footer>
</Page>"""

GUIDED = [
    {
        "title": "1. Edit",
        "prompt": "Make the main call to action larger and say 'Start free trial'",
        "role": "designer",
        "hint": "Two edits on a free-standing button. Untick one, apply the rest, then undo.",
    },
    {
        "title": "2. Add",
        "prompt": "Add a 'Most popular' badge to the Pro card",
        "role": "designer",
        "hint": "A new component is inserted under the Pro plan and given a fresh id.",
    },
    {
        "title": "3. Blocked",
        "prompt": "Change the checkout button to red",
        "role": "designer",
        "hint": "The checkout belongs to engineering and red is not a design-system colour, so the validator "
        "refuses and says why,"
        " however the planner words it. Then switch to Engineer and try 'Make the pay button secondary'.",
    },
]
