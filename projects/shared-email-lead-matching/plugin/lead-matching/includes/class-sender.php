<?php

namespace LeadMatching;

/**
 * The worker. First it decides who is who, then it sends. Both calls carry an External ID and write the
 * whole record, so sending again after a lost answer, or after the worker died, changes nothing.
 */
final class Sender
{
    public function __construct(private Store $store, private SalesforceClient $client, private string $rule, private $afterSend = null)
    {
    }

    public function decide(): void
    {
        $this->store->locked(function () {
            $entries = $this->store->entries();
            foreach ($this->store->undecided() as $row) {
                $d = PersonMatcher::decide($this->rule, $row, $entries);
                $key = $d['entry'] ?? $row['submission_id'];
                $this->store->decided((int) $row['id'], $key, $d['verdict'], $d['maybe'], $d['why']);
                $entries[$key][] = $row;
            }
        });
    }

    public function run(int $limit = 50): int
    {
        $this->decide();
        for ($done = 0; $done < $limit && ($row = $this->store->claim()); $done++) {
            $this->send($row);
        }
        return $done;
    }

    private function send(array $row): void
    {
        $answer = $this->client->upsert('Lead', 'Entry_Id__c', $row['entry_key'], self::lead($this->rule, $this->store->entry($row['entry_key'])));
        if ($answer['ok']) {
            $answer = $this->client->upsert('Form_Request__c', 'Submission_Id__c', $row['submission_id'], [
                'Entry_Id__c' => $row['entry_key'], 'FirstName__c' => $row['first_name'], 'LastName__c' => $row['last_name'],
                'Email__c' => $row['email'], 'Phone__c' => $row['phone'], 'Wearer__c' => $row['wearer'],
                'UTM_Source__c' => $row['utm_source'], 'UTM_Campaign__c' => $row['utm_campaign'], 'Asked_At__c' => $row['created_at'],
            ]);
        }
        if ($this->afterSend) {
            ($this->afterSend)($row);
        }
        if ($answer['ok']) {
            $this->store->sent($row);
        } elseif ($answer['retry']) {
            $this->store->later($row, $answer['error']);
        } else {
            $this->store->refused($row, $answer['error'], $answer['field']);
        }
    }

    /**
     * The entry the sales team calls. The email and phone rules write the newest request over it, as a plain
     * upsert does. The name rule keeps who asked first. Under every rule the first ad stays.
     */
    public static function lead(string $rule, array $rows): array
    {
        $first = $rows[0];
        $shown = $rule === 'name' ? $first : $rows[count($rows) - 1];
        $later = array_filter(array_column(array_slice($rows, 1), 'utm_source'));
        return [
            'FirstName' => $shown['first_name'], 'LastName' => $shown['last_name'], 'Email' => Normalizer::email($shown['email']),
            'Phone' => $shown['phone'], 'Street' => $shown['street'] ?? '', 'Wearer__c' => $shown['wearer'],
            'First_UTM_Source__c' => $first['utm_source'] ?? '', 'First_UTM_Medium__c' => $first['utm_medium'] ?? '',
            'First_UTM_Campaign__c' => $first['utm_campaign'] ?? '', 'Later_UTM_Sources__c' => implode(', ', $later),
            'Request_Count__c' => count($rows), 'Maybe_Same_As__c' => $first['maybe_keys'] ?? '',
        ];
    }
}
