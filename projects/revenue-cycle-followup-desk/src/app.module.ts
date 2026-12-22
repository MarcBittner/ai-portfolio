import { Module } from "@nestjs/common";
import { ApiController, PublicController } from "./api.controller";
import { AuditService } from "./audit.service";
import { CertifyService } from "./certify.service";
import { ClaimsService } from "./claims.service";
import { FeedsService } from "./feeds.service";
import { PrismaService } from "./prisma.service";
import { ResetService } from "./reset.service";

@Module({
  controllers: [PublicController, ApiController],
  providers: [PrismaService, AuditService, FeedsService, ClaimsService, CertifyService, ResetService],
})
export class AppModule {}
