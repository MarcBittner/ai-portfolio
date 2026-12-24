<?php

declare(strict_types=1);

namespace Abuse\Domain;

/** Invented data. `genuine` is ground truth a real system would not have; it is what lets mistakes be counted. */
final class Scenario
{
    public const TEAMS = ['security' => 'Security', 'safety' => 'Trust & Safety', 'fairplay' => 'Fair Play'];

    /** @return array<string, array<string, mixed>> */
    public function campaigns(): array
    {
        return [
            'logins' => [
                'title' => 'Stolen logins feeding a cheat ring',
                'summary' => 'Taken-over accounts are playing with engine help and sending scam links. Each team holds one piece.',
                'risk' => 'Members lose their accounts, rated games are decided by software, and scam links reach other players.',
                'owner' => 'Account security',
                'dueDays' => 14,
                'control' => ['label' => 'Sign-in attempts allowed per device per hour', 'unit' => 'sign-ins', 'max' => 12, 'start' => 10],
                'accounts' => [
                    $this->account('knightfall_22', false, 'D-41', 'card-88', 'net-hosting', ['security' => '37 failed sign-ins, then success from a new device']),
                    $this->account('rookie_ramen', false, 'D-41', null, 'net-hosting', ['fairplay' => 'Moves match the engine 96% over 14 games']),
                    $this->account('pawnstorm_ok', false, 'D-41', null, 'net-hosting', []),
                    $this->account('e4_enjoyer', false, 'D-77', 'card-88', 'net-hosting', ['safety' => 'Six reports of the same prize link in chat']),
                    $this->account('castle_late', false, 'D-77', null, 'net-hosting', []),
                    $this->account('fianchetta', false, 'D-77', null, 'net-hosting', ['fairplay' => 'Rating up 410 points in two days']),
                    $this->account('vpn_traveller', true, 'D-12', 'card-31', 'net-hosting', []),
                    $this->account('night_bishop', true, 'D-19', null, 'net-hosting', []),
                    $this->account('tempo_tess', true, 'D-23', 'card-52', 'net-hosting', []),
                ],
                'events' => [
                    ...$this->burst('D-41', 20, false),
                    ...$this->burst('D-77', 20, false),
                    ...$this->burst('D-12', 4, true),
                    ...$this->burst('D-19', 2, true),
                    ...$this->burst('D-23', 3, true),
                ],
            ],
            'trials' => [
                'title' => 'One payment card behind a run of free trials',
                'summary' => 'New premium trials on one card are being used to message young members.',
                'risk' => 'Adults outside our checks can contact children, and free trials are being farmed.',
                'owner' => 'Payments',
                'dueDays' => 7,
                'control' => ['label' => 'Free trials allowed per payment card', 'unit' => 'trial starts', 'max' => 8, 'start' => 8],
                'accounts' => [
                    $this->account('coach_vik_01', false, 'D-90', 'card-07', 'net-school', ['safety' => 'Parent report: asked a child to move to another app']),
                    $this->account('coach_vik_02', false, 'D-91', 'card-07', 'net-school', ['safety' => 'Same opening message sent to 11 junior accounts']),
                    $this->account('free_lessons_4u', false, 'D-92', 'card-07', 'net-mobile', ['security' => 'Signed up by script: form filled in 0.4 seconds']),
                    $this->account('endgame_pal', false, 'D-92', 'card-07', 'net-mobile', []),
                    $this->account('gm_secrets', false, 'D-93', 'card-07', 'net-school', []),
                    $this->account('lucy_learns', true, 'D-55', 'card-64', 'net-school', []),
                    $this->account('omar_plays', true, 'D-56', null, 'net-school', []),
                    $this->account('class_captain', true, 'D-57', null, 'net-school', []),
                    $this->account('mr_adeyemi', true, 'D-58', 'card-70', 'net-school', []),
                    $this->account('sam_on_bus', true, 'D-59', null, 'net-mobile', []),
                ],
                'events' => [
                    ...$this->burst('card-07', 12, false),
                    ...$this->burst('card-64', 2, true),
                    ...$this->burst('card-70', 1, true),
                ],
            ],
            'prizes' => [
                'title' => 'Spare accounts farming a prize tournament',
                'summary' => 'Alternate accounts lose on purpose to lift one player into the prize places.',
                'risk' => 'Prize money goes to cheats and honest players stop entering events.',
                'owner' => 'Events platform',
                'dueDays' => 21,
                'control' => ['label' => 'Entries allowed per device per prize event', 'unit' => 'entries', 'max' => 8, 'start' => 6],
                'accounts' => [
                    $this->account('crown_chaser', false, 'D-03', 'card-15', 'net-home-a', ['fairplay' => 'Wins 19 straight against accounts that resign early']),
                    $this->account('alt_alpha', false, 'D-03', null, 'net-home-a', ['fairplay' => 'Resigned before move 8 in 9 games']),
                    $this->account('alt_bravo', false, 'D-04', null, 'net-home-a', []),
                    $this->account('alt_charlie', false, 'D-04', 'card-15', 'net-home-a', ['security' => 'Shares a password reset address with alt_alpha']),
                    $this->account('alt_delta', false, 'D-05', 'card-15', 'net-home-a', []),
                    $this->account('little_sister', true, 'D-03', null, 'net-home-a', []),
                    $this->account('flatmate_jo', true, 'D-08', 'card-29', 'net-home-a', []),
                ],
                'events' => [
                    ...$this->burst('D-03', 10, false),
                    ...$this->burst('D-04', 10, false),
                    ...$this->burst('D-05', 10, false),
                    ...$this->burst('D-03', 1, true),
                    ...$this->burst('D-08', 2, true),
                ],
            ],
        ];
    }

    /**
     * @param array<string, string> $flags
     *
     * @return array{name: string, genuine: bool, device: string, card: ?string, network: string, flags: array<string, string>}
     */
    private function account(string $name, bool $genuine, string $device, ?string $card, string $network, array $flags): array
    {
        return ['name' => $name, 'genuine' => $genuine, 'device' => $device, 'card' => $card, 'network' => $network, 'flags' => $flags];
    }

    /** @return list<array{key: string, genuine: bool}> */
    private function burst(string $key, int $count, bool $genuine): array
    {
        return array_fill(0, $count, ['key' => $key, 'genuine' => $genuine]);
    }
}
