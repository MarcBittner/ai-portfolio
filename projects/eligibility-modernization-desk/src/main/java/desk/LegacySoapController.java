package desk;

import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
class LegacySoapController {
    @PostMapping(path = "/legacy/eligibility", consumes = "text/xml", produces = "text/xml")
    String determine(@RequestBody String envelope) {
        return Soap.response(LegacyRules.decide(Soap.readRequest(envelope)));
    }
}
