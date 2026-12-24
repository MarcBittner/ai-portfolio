import { PhpNode } from 'php-wasm/PhpNode';
import * as sqlite from 'php-wasm-sqlite';
import { type Php, wrapPhp } from '../bench/php';

export const nodePhp = (): Promise<Php> => wrapPhp(new PhpNode({ version: '8.3', sharedLibs: [sqlite as never] }) as never);
