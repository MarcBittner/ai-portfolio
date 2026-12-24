import { z } from "zod";

// Zod compiles its parsers with eval otherwise, which the content security policy forbids.
z.config({ jitless: true });
