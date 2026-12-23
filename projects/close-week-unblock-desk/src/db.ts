import "reflect-metadata";
import { Column, CreateDateColumn, DataSource, Entity, Index, PrimaryColumn, PrimaryGeneratedColumn } from "typeorm";

@Entity()
export class DecisionRow {
  @PrimaryColumn("text") blockerId!: string;
  @Column("text") optionId!: string;
  @Column("text") reason!: string;
  @Column("text") evidence!: string;
  @CreateDateColumn({ type: "timestamptz" }) at!: Date;
}

@Entity()
export class BankLine {
  @PrimaryGeneratedColumn() id!: number;
  @Column("text") run!: string;
  @Column("text") bankTxnId!: string;
  @Column("int") cents!: number;
}

@Entity()
@Index(["run", "bankTxnId"], { unique: true })
export class KeyedBankLine {
  @PrimaryGeneratedColumn() id!: number;
  @Column("text") run!: string;
  @Column("text") bankTxnId!: string;
  @Column("int") cents!: number;
}

export async function connect(url: string): Promise<DataSource> {
  const db = new DataSource({
    type: "postgres",
    url,
    entities: [DecisionRow, BankLine, KeyedBankLine],
    synchronize: true,
    extra: { max: 8 },
  });
  return db.initialize();
}
