<?php

namespace LeadMatching;

/** Update-or-create by External ID, in the shape of Salesforce's REST interface. */
final class SalesforceClient
{
    /** @param callable(string,string,string):array{0:int,1:string} $transport status 0 means no answer arrived */
    public function __construct(private string $base, private $transport)
    {
    }

    public static function curl(): callable
    {
        return function (string $method, string $url, string $body): array {
            $c = curl_init($url);
            curl_setopt_array($c, [CURLOPT_CUSTOMREQUEST => $method, CURLOPT_POSTFIELDS => $body, CURLOPT_TIMEOUT => 10,
                CURLOPT_RETURNTRANSFER => true, CURLOPT_HTTPHEADER => ['Content-Type: application/json']]);
            $answer = curl_exec($c);
            return $answer === false ? [0, curl_error($c)] : [(int) curl_getinfo($c, CURLINFO_RESPONSE_CODE), $answer];
        };
    }

    /** @return array{ok:bool,retry:bool,field:string,error:string} */
    public function upsert(string $object, string $externalField, string $id, array $record): array
    {
        $url = rtrim($this->base, '/') . "/services/data/v61.0/sobjects/$object/$externalField/" . rawurlencode($id);
        [$status, $body] = ($this->transport)('PATCH', $url, json_encode($record));
        if ($status === 200 || $status === 201) {
            return ['ok' => true, 'retry' => false, 'field' => '', 'error' => ''];
        }
        $first = json_decode((string) $body, true)[0] ?? [];
        $code = is_array($first) ? ($first['errorCode'] ?? '') : '';
        $retry = $status === 0 || $status === 429 || $status >= 500 || $code === 'REQUEST_LIMIT_EXCEEDED';
        $error = match (true) {
            $status === 0 => 'no answer arrived',
            $status === 300 => 'several records carry this External ID',
            default => trim("$status $code"),
        };
        return ['ok' => false, 'retry' => $retry, 'field' => is_array($first) ? ($first['fields'][0] ?? '') : '', 'error' => $error];
    }
}
