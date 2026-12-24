import { Injectable, UnprocessableEntityException } from '@nestjs/common';
import type { PipeTransform } from '@nestjs/common';
import type { z } from 'zod';

@Injectable()
export class ZodPipe<T> implements PipeTransform<unknown, T> {
  constructor(private readonly shape: z.ZodType<T>) {}
  transform(value: unknown): T {
    const result = this.shape.safeParse(value);
    if (result.success) return result.data;
    throw new UnprocessableEntityException(result.error.issues.map((i) => `${i.path.join('.') || 'body'}: ${i.message}`).join('; '));
  }
}
