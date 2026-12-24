import { citext } from "@electric-sql/pglite/contrib/citext";
import { pg_trgm } from "@electric-sql/pglite/contrib/pg_trgm";
import { pgcrypto } from "@electric-sql/pglite/contrib/pgcrypto";
import { uuid_ossp } from "@electric-sql/pglite/contrib/uuid_ossp";

/** The extensions that migrations of small apps ask for most. Others fail and are listed. */
export const extensions = { citext, pg_trgm, pgcrypto, uuid_ossp };
