create table member (
    id            text primary key,
    profile       text not null,
    balance_cents bigint not null,
    question      text,
    paid_late     boolean not null
);

create table txn (
    id           bigserial primary key,
    member_id    text   not null references member on delete cascade,
    posted       date   not null,
    amount_cents bigint not null,
    description  text   not null
);
create index txn_member_posted on txn (member_id, posted);

create table payroll_link (
    member_id      text primary key references member on delete cascade,
    frequency_days int    not null,
    net_cents      bigint not null,
    next_pay       date   not null
);

create table advance (
    idempotency_key text primary key,
    member_id       text   not null references member on delete cascade,
    amount_cents    bigint not null,
    repay_on        date   not null
);
create unique index advance_one_open on advance (member_id);
