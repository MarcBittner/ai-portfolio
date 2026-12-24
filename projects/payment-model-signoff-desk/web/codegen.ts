import type { CodegenConfig } from '@graphql-codegen/cli';

const config: CodegenConfig = {
  schema: '../graph/schema.graphqls',
  documents: 'src/operations.graphql',
  generates: {
    'src/generated.ts': {
      plugins: ['typescript', 'typescript-operations', 'typed-document-node', 'fragment-matcher'],
      config: { useTypeImports: true, enumsAsTypes: true, scalars: { Time: 'string' }, avoidOptionals: true },
    },
  },
};
export default config;
