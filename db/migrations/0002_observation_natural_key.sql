-- 0002: rebuild the observation natural key with dataset scope.
--
-- 0001 declares `create unique index if not exists ux_observation_natural_key`.
-- PostgreSQL does not update an existing index when its definition changes, so
-- a database migrated before dataset_id was added would keep the old global
-- natural key. Rebuilding the index is safe: adding dataset_id can only relax
-- uniqueness, so existing observations remain valid and no rows are changed.

drop index if exists ux_observation_natural_key;

create unique index ux_observation_natural_key on observations (
  coalesce(dataset_id, ''),
  indicator_code,
  coalesce(geography_id, ''),
  coalesce(commodity_id, ''),
  coalesce(market_id, ''),
  observation_period,
  status_type,
  unit_code
);
