import { Module } from "@nestjs/common";
import { GateController, GateState } from "./gate.controller";

@Module({ controllers: [GateController], providers: [GateState] })
export class AppModule {}
