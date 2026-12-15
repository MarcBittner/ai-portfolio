import { GraphQLError } from 'graphql';

export class DomainError extends GraphQLError {
  constructor(code: string, message: string) {
    super(message, { extensions: { code } });
  }
}
