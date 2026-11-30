"""Walk-through of the GLOF kit: a lake you describe, its peak discharge with real-event context, its hydrograph,
and nearby documented outbursts. Run: python example.py"""
import glof_utils, glof_events_utils

area_m2 = 250_000                                    # a lake mapped at 0.25 km2
volume = glof_utils.huggel_volume_from_area_m2(area_m2)
peak = glof_utils.popov_peak_discharge_m3s(volume)
print(f"lake {area_m2/1e6:.2f} km2 -> volume {volume/1e6:.2f} Mm3 (Huggel 2002) -> Popov peak {peak:,.0f} m3/s")
print("documented events of this type:", glof_events_utils.empirical_band(peak, "Moraine dammed"))

h = glof_utils.outburst_hydrograph(volume, peak)
print(f"hydrograph: {h['duration_hr']:.2f} h long, peak at {h['time_to_peak_hr']:.2f} h, {len(h['times_hr'])} points")

ev = glof_events_utils.events_near(74.6, 36.4, radius_km=50, max_results=3)
for e in ev:
    print(f"past event: {e['lake_name']} {int(e['year']) if e['year'] else ''}, {e['lake_type']}, {e['distance_km']} km away")
print("Shishper 2022 preset:", glof_utils.KNOWN_GB_LAKES.get("shishper_2022", {}).get("documented_peak_discharge_m3s"), "m3/s")
