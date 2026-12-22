create table if not exists reading_plain (device_id text not null, seq int not null, value int not null);
create table if not exists reading_keyed (device_id text not null, seq int not null, value int not null, primary key (device_id, seq));
create table if not exists dead_letter (payload text not null);
