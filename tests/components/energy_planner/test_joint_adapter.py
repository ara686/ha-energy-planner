from datetime import UTC, datetime, timedelta

import pytest
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import entity_registry as er
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.energy_planner.const import (
    CONF_BATTERY_CAPACITY_ENTITY,
    CONF_BATTERY_MIN_SOC_ENTITY,
    CONF_BATTERY_SOC_ENTITY,
    CONF_FORECAST_HORIZON_HOURS,
    CONF_HOME_ENERGY_ENTITY,
    CONF_MANAGED_ENERGY_ENTITY,
    CONF_MANAGED_LOAD_TYPE,
    CONF_NOMINAL_POWER_KW,
    CONF_PRIORITY,
    CONF_REQUESTED_ENERGY_ENTITY,
    CONF_SOLCAST_TODAY_ENTITY,
    DOMAIN,
    MANAGED_LOAD_SUBENTRY,
    MANAGED_LOAD_TYPE_GENERIC,
)
from custom_components.energy_planner.coordinator import build_planner_result
from custom_components.energy_planner.joint_adapter import _publish_managed_results
from custom_components.energy_planner.joint_options import normalize_joint_options
from custom_components.energy_planner.joint_plan import JointResult
from custom_components.energy_planner.models import PlannerResult

from .conftest import options_data, options_flow_input, set_source_states


def test_joint_shadow_uses_snapshot_without_replacing_public_targets(
    hass, config_entry
):
    set_source_states(hass)
    result = build_planner_result(
        hass, config_entry, now=datetime(2026, 9, 14, tzinfo=UTC)
    )
    assert result.plan["joint_planning_mode"] == "shadow"
    assert result.debug["joint_comparison"]["same_state_snapshot"]
    assert (
        result.debug["joint_comparison"]["values"]["target_soc"]["compatibility"]
        == result.plan["target_soc"]
    )
    assert result.debug["joint_plan"]["points"]
    assert result.plan["soc_forecast"]["source"] == "ha_entities"


def test_joint_advisory_switches_forecasts_together(hass, config_entry):
    set_source_states(hass)
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry,
        options={**config_entry.options, "joint_planning_mode": "advisory"},
    )
    result = build_planner_result(
        hass, config_entry, now=datetime(2026, 9, 14, tzinfo=UTC)
    )
    assert result.plan["target_soc"] == result.plan["joint_summary"]["target_soc"]
    for name in ("soc_forecast", "soc_forecast_planned", "soc_forecast_with_managed"):
        assert result.plan[name]["source"] == "joint_plan"
    assert (
        result.plan["soc_forecast"]["points"][-1]["soc_percent"]
        == result.plan["soc_at_forecast_horizon"]
    )


def _advisory_pool_entry(hass, now: datetime) -> MockConfigEntry:
    set_source_states(hass)
    hass.states.async_set(
        "input_number.pool_requested_energy",
        "2",
        {"unit_of_measurement": "kWh"},
    )
    hass.states.async_set(
        "sensor.solcast_today",
        "0",
        {
            "detailedForecast": [
                {
                    "period_start": (
                        now.replace(hour=0) + timedelta(hours=index)
                    ).isoformat(),
                    "pv_estimate": 3 if 32 <= index < 40 else 0,
                    "period_minutes": 60,
                }
                for index in range(48)
            ],
            "generated_at_monotonic": hass.loop.time(),
        },
    )
    return MockConfigEntry(
        domain=DOMAIN,
        title="Energy Planner",
        data={
            CONF_BATTERY_SOC_ENTITY: "sensor.battery_soc",
            CONF_BATTERY_CAPACITY_ENTITY: "sensor.battery_capacity",
            CONF_BATTERY_MIN_SOC_ENTITY: "sensor.battery_min_soc",
            CONF_HOME_ENERGY_ENTITY: "sensor.home_energy_total",
            CONF_SOLCAST_TODAY_ENTITY: "sensor.solcast_today",
        },
        options={
            **options_data(**{CONF_FORECAST_HORIZON_HOURS: 48}),
            "joint_planning_mode": "advisory",
        },
        unique_id=DOMAIN,
        version=5,
        subentries_data=(
            {
                "data": {
                    CONF_MANAGED_ENERGY_ENTITY: "sensor.ev_energy_total",
                    CONF_MANAGED_LOAD_TYPE: MANAGED_LOAD_TYPE_GENERIC,
                    CONF_PRIORITY: 100,
                    CONF_REQUESTED_ENERGY_ENTITY: "input_number.pool_requested_energy",
                    CONF_NOMINAL_POWER_KW: 1,
                },
                "subentry_type": MANAGED_LOAD_SUBENTRY,
                "title": "Pool",
                "unique_id": "sensor.ev_energy_total",
            },
        ),
    )


async def test_joint_advisory_keeps_base_and_managed_soc_curves_distinct(hass):
    now = datetime(2026, 9, 14, tzinfo=UTC)
    entry = _advisory_pool_entry(hass, now)
    result = build_planner_result(hass, entry, now=now)

    base = result.plan["soc_forecast_planned"]["points"]
    managed = result.plan["soc_forecast_with_managed"]["points"]
    active = [
        (plain, controlled)
        for plain, controlled in zip(base, managed, strict=True)
        if controlled["managed_consumption_kwh"] > 0
    ]
    assert active
    assert all(
        controlled["soc_percent"] < plain["soc_percent"] for plain, controlled in active
    )
    assert all(
        controlled["solar_kwh"] >= controlled["consumption_kwh"]
        for _plain, controlled in active
    )
    assert all(
        controlled["grid_import_kwh"] <= plain["grid_import_kwh"] + 1e-6
        for plain, controlled in zip(base, managed, strict=True)
    )

    tomorrow = (now + timedelta(days=1)).date().isoformat()
    baseline_surplus = sum(
        point["unused_surplus_kwh"]
        for point in base
        if point["start"].startswith(tomorrow)
    )
    remaining_surplus = sum(
        point["unused_surplus_kwh"]
        for point in managed
        if point["start"].startswith(tomorrow)
    )
    assert baseline_surplus > remaining_surplus > 0
    assert result.plan["unused_surplus_tomorrow_kwh"] == pytest.approx(baseline_surplus)
    assert result.plan["unallocated_surplus_tomorrow_kwh"] == pytest.approx(
        remaining_surplus
    )
    allocation = result.plan["surplus_allocation"]
    assert allocation["available_surplus_kwh"] == pytest.approx(baseline_surplus)
    assert allocation["unallocated_surplus_kwh"] == pytest.approx(remaining_surplus)
    daily_surplus = next(
        day for day in result.plan["unused_surplus_by_day"] if day["date"] == tomorrow
    )
    assert daily_surplus["unused_surplus_kwh"] == pytest.approx(baseline_surplus)
    assert result.plan["unused_surplus_kwh_total"] == pytest.approx(
        sum(point["unused_surplus_kwh"] for point in base)
    )

    entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    entry.runtime_data.async_set_updated_data(result)
    await hass.async_block_till_done()

    registry = er.async_get(hass)
    for key, expected in (
        ("unused_surplus_tomorrow_kwh", baseline_surplus),
        ("unallocated_surplus_tomorrow_kwh", remaining_surplus),
    ):
        entity_id = registry.async_get_entity_id(
            "sensor", DOMAIN, f"{entry.entry_id}_{key}"
        )
        state = hass.states.get(entity_id)
        assert state is not None
        assert float(state.state) == pytest.approx(expected)
        assert state.attributes["unit_of_measurement"] == "kWh"


async def test_advisory_tomorrow_surplus_uses_available_solcast_data(hass, freezer):
    now = datetime(2026, 9, 14, tzinfo=UTC)
    freezer.move_to(now)
    await hass.config.async_set_time_zone("UTC")
    entry = _advisory_pool_entry(hass, now)
    entry.add_to_hass(hass)
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()

    entity_id = er.async_get(hass).async_get_entity_id(
        "sensor", DOMAIN, f"{entry.entry_id}_unused_surplus_tomorrow_kwh"
    )
    complete = hass.states.get(entity_id)
    assert complete.attributes["solar_coverage_percent"] == 100
    expected_kwh = float(complete.state)
    assert expected_kwh == pytest.approx(5.66, abs=0.005)

    source = hass.states.get("sensor.solcast_today")
    forecast = source.attributes["detailedForecast"]

    async def recalculate_with_forecast(periods):
        hass.states.async_set(
            source.entity_id,
            source.state,
            {**source.attributes, "detailedForecast": periods},
        )
        await entry.runtime_data.async_refresh()
        return hass.states.get(entity_id)

    # Tomorrow at 08:00 is a productive hour.
    partial = await recalculate_with_forecast(forecast[:32] + forecast[33:])
    assert partial.state != STATE_UNAVAILABLE
    assert partial.attributes["solar_coverage_percent"] == 96
    assert float(partial.state) == pytest.approx(2.64, abs=0.005)

    missing = await recalculate_with_forecast(forecast[:24])
    assert missing.state == STATE_UNAVAILABLE

    # Even one covered minute of zero production is a valid forecast.
    zero = await recalculate_with_forecast(
        [*forecast[:24], {**forecast[24], "period_minutes": 1}]
    )
    assert float(zero.state) == 0
    assert zero.attributes["unit_of_measurement"] == "kWh"

    # A fully covered day can also have production but no surplus.
    low_solar = await recalculate_with_forecast(
        [{**p, "pv_estimate": min(p["pv_estimate"], 0.1)} for p in forecast]
    )
    assert low_solar.attributes["solar_coverage_percent"] == 100
    assert float(low_solar.state) == 0

    # Restore tomorrow and leave a gap today, when PV production was zero.
    recovered = await recalculate_with_forecast(forecast[:8] + forecast[9:])
    assert recovered.attributes["solar_coverage_percent"] == 100
    assert float(recovered.state) == pytest.approx(expected_kwh)


@pytest.mark.parametrize("remaining_surplus", [0.0, 0.18, 5.74])
def test_advisory_unused_surplus_stays_before_allocation_for_each_day(
    remaining_surplus,
):
    now = datetime(2026, 11, 4, tzinfo=UTC)
    result = PlannerResult(state="ok", updated=now)

    def ledger(surplus):
        return JointResult(
            summary={},
            points=[
                {
                    "start": (now + timedelta(days=day)).isoformat(),
                    "unused_surplus_kwh": surplus,
                    "solar_kwh": 10,
                    "home_kwh": 1,
                    "consumption_kwh": 1 + 5.74 - surplus,
                    "managed_by_source": {},
                }
                for day in range(2)
            ],
            nt_targets=[],
            vehicles={},
            water={},
            warnings=[],
        )

    _publish_managed_results(
        result,
        ledger(remaining_surplus),
        ledger(5.74),
        [],
        [],
        now,
        tomorrow_has_solar_data=True,
    )

    assert result.plan["unused_surplus_kwh"] == 5.74
    assert result.plan["unused_surplus_tomorrow_kwh"] == 5.74
    assert result.plan["unused_surplus_kwh_total"] == 11.48
    assert result.plan["unused_surplus_by_day"] == [
        {"date": "2026-11-04", "unused_surplus_kwh": 5.74},
        {"date": "2026-11-05", "unused_surplus_kwh": 5.74},
    ]
    assert result.plan["unallocated_surplus_tomorrow_kwh"] == remaining_surplus
    assert result.plan["surplus_allocation_today"]["unallocated_surplus_kwh"] == (
        remaining_surplus
    )


@pytest.mark.parametrize(
    "values",
    [
        {"joint_ev_phases": 2},
        {"joint_voltage": float("nan")},
        {"joint_water_minimum": 50, "joint_water_normal": 45},
        {"joint_water_deadline": "oops"},
        {"joint_minimum_ev_current": 5},
    ],
)
def test_invalid_joint_options(values):
    with pytest.raises(ValueError):
        normalize_joint_options(values)


async def test_joint_options_flow_preserves_mode_and_limits(hass, config_entry):
    config_entry.add_to_hass(hass)
    result = await hass.config_entries.options.async_init(config_entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        user_input={
            **options_flow_input(),
            "joint_planning_mode": "shadow",
            "joint_grid_import_limit_kw": 17.25,
            "joint_ev_phases": 1,
        },
    )
    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"]["joint_grid_import_limit_kw"] == 17.25
    assert result["data"]["joint_ev_phases"] == 1


def test_invalid_configured_limit_unavailable_then_recovers(hass, config_entry):
    set_source_states(hass)
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry,
        options={
            **config_entry.options,
            "joint_planning_mode": "advisory",
            "joint_export_limit_entity": "sensor.limit",
        },
    )
    hass.states.async_set("sensor.limit", "unavailable", {"unit_of_measurement": "W"})
    result = build_planner_result(
        hass, config_entry, now=datetime(2026, 9, 14, tzinfo=UTC)
    )
    assert result.state == "insufficient_data"
    assert result.plan["joint_summary"]["target_soc"] is None
    hass.states.async_set("sensor.limit", "3000", {"unit_of_measurement": "W"})
    result = build_planner_result(
        hass, config_entry, now=datetime(2026, 9, 14, tzinfo=UTC)
    )
    assert result.state in {"ok", "warning"}
    assert not any(
        w.startswith("invalid_limit_source:")
        for w in result.debug["joint_plan"]["warnings"]
    )


async def test_advisory_warnings_stay_in_diagnostics_after_upgrade(hass, config_entry):
    from homeassistant.helpers import issue_registry as ir
    from homeassistant.setup import async_setup_component

    from custom_components.energy_planner.const import DOMAIN
    from custom_components.energy_planner.diagnostics import (
        async_get_config_entry_diagnostics,
    )

    set_source_states(hass)
    config_entry.add_to_hass(hass)
    hass.config_entries.async_update_entry(
        config_entry,
        options={**config_entry.options, "joint_planning_mode": "advisory"},
    )
    issue_id = f"joint_plan_{config_entry.entry_id}"
    ir.async_create_issue(
        hass,
        DOMAIN,
        issue_id,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key="joint_plan_incomplete",
    )
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is not None
    assert await async_setup_component(hass, DOMAIN, {})
    await hass.async_block_till_done()
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None

    await hass.services.async_call(DOMAIN, "recalculate", {}, blocking=True)
    assert ir.async_get(hass).async_get_issue(DOMAIN, issue_id) is None
    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)
    assert "phase_load_distribution_unverified" in diagnostics["joint_plan"]["warnings"]
