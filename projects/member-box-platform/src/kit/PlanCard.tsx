import { Box, Button, Heading, Stack, Text } from "@chakra-ui/react";

export type Plan = { id: string; name: string; cadence: string; price: number; team: string };

export const PLANS: Plan[] = [
  { id: "sample", name: "Sample box", cadence: "every month", price: 14, team: "Acquisition team" },
  { id: "full", name: "Full-size box", cadence: "every month", price: 32, team: "Membership team" },
  { id: "quarterly", name: "Quarterly edit", cadence: "every 3 months", price: 60, team: "Commerce team" },
];

export type KitTheme = { accent: string; skipLabel: string; version: number };

export function PlanCard({ plan, theme }: { plan: Plan; theme: KitTheme }) {
  return (
    <Box borderWidth="1px" borderRadius="lg" p={4} bg="white" data-testid={`plan-${plan.id}`}>
      <Text fontSize="xs" color="gray.600">{plan.team}</Text>
      <Heading size="sm" mt={1}>{plan.name}</Heading>
      <Text fontSize="sm">${plan.price} {plan.cadence}</Text>
      <Stack mt={3} spacing={2}>
        <Button size="sm" bg={theme.accent} color="white" _hover={{ bg: theme.accent, opacity: 0.9 }}>Customize box</Button>
        <Button size="sm" variant="outline" borderColor={theme.accent} color={theme.accent}>{theme.skipLabel}</Button>
      </Stack>
      <Text fontSize="xs" color="gray.600" mt={2}>kit v{theme.version}</Text>
    </Box>
  );
}
