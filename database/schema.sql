-- Run this entire script in Supabase Dashboard > SQL Editor.
create table if not exists public.profiles (
  email text primary key,
  full_name text not null,
  role text not null default 'viewer' check (role in ('admin','issuer','viewer')),
  active boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists public.numbering_sequences (
  year integer primary key,
  last_sequence_number integer not null default 0,
  updated_at timestamptz not null default now()
);

create table if not exists public.tsr_records (
  id bigint generated always as identity primary key,
  tsr_number text not null unique,
  sequence_number integer not null,
  year integer not null,
  issue_date date not null,
  aircraft_type text,
  aircraft_registration text not null,
  flight_number text,
  station text,
  ata_chapter text,
  repeat_status text,
  defect_criticality text,
  compliance_category text not null,
  compliance_days integer,
  compliance_start_date date not null,
  cutoff_date date,
  cutoff_datetime timestamptz,
  defect_subject text not null,
  defect_description text,
  recommended_action text,
  fim_reference text,
  amm_reference text,
  mat_history text,
  issuing_engineer text not null,
  department text,
  remarks text,
  status text not null default 'Issued',
  created_by text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique(year, sequence_number)
);

create table if not exists public.audit_logs (
  id bigint generated always as identity primary key,
  username text,
  action text not null,
  tsr_number text,
  details jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

-- Atomic number allocation: safe when two issuing officers submit at the same time.
create or replace function public.create_tsr(p_data jsonb)
returns jsonb
language plpgsql
security definer
set search_path = public
as $$
declare
  v_year integer;
  v_seq integer;
  v_number text;
  v_row public.tsr_records;
begin
  v_year := extract(year from (p_data->>'issue_date')::date)::integer;

  insert into public.numbering_sequences(year, last_sequence_number)
  values (v_year, 1)
  on conflict (year) do update
    set last_sequence_number = public.numbering_sequences.last_sequence_number + 1,
        updated_at = now()
  returning last_sequence_number into v_seq;

  v_number := 'TSR#' || lpad(v_seq::text, 3, '0') || '/' || right(v_year::text, 2);

  insert into public.tsr_records (
    tsr_number, sequence_number, year, issue_date, aircraft_type,
    aircraft_registration, flight_number, station, ata_chapter,
    repeat_status, defect_criticality, compliance_category, compliance_days,
    compliance_start_date, cutoff_date, cutoff_datetime, defect_subject,
    defect_description, recommended_action, fim_reference, amm_reference,
    mat_history, issuing_engineer, department, remarks, status, created_by
  ) values (
    v_number, v_seq, v_year, (p_data->>'issue_date')::date,
    nullif(p_data->>'aircraft_type',''), nullif(p_data->>'aircraft_registration',''),
    nullif(p_data->>'flight_number',''), nullif(p_data->>'station',''),
    nullif(p_data->>'ata_chapter',''), nullif(p_data->>'repeat_status',''),
    nullif(p_data->>'defect_criticality',''), p_data->>'compliance_category',
    nullif(p_data->>'compliance_days','')::integer,
    (p_data->>'compliance_start_date')::date,
    nullif(p_data->>'cutoff_date','')::date,
    nullif(p_data->>'cutoff_datetime','')::timestamptz,
    p_data->>'defect_subject', nullif(p_data->>'defect_description',''),
    nullif(p_data->>'recommended_action',''), nullif(p_data->>'fim_reference',''),
    nullif(p_data->>'amm_reference',''), nullif(p_data->>'mat_history',''),
    p_data->>'issuing_engineer', nullif(p_data->>'department',''),
    nullif(p_data->>'remarks',''), coalesce(p_data->>'status','Issued'),
    nullif(p_data->>'created_by','')
  ) returning * into v_row;

  return to_jsonb(v_row);
end;
$$;

-- The application uses the service-role key only on the server.
-- Never put that key in frontend code or share it with employees.
revoke all on function public.create_tsr(jsonb) from public;
grant execute on function public.create_tsr(jsonb) to service_role;
