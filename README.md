# Lorcana calendar

A calendar of Disney Lorcana events that your phone can subscribe to. Every morning a GitHub job downloads upcoming events from the Ravensburger Play Hub and rewrites `lorcana.ics`. Calendar apps pick up the changes by themselves.

The calendar holds:
- Play Hub events within `radius_km` of the town in `config.json` (league and casual nights only if `include_league_nights` is true)
- every Challenge and CCQ the Play Hub lists, whatever the distance
- the events in `extra_events.json`, for big events that are not on the Play Hub yet

Each event's notes start with its Play Hub link.

## Subscribe on iPhone

Settings → Apps → Calendar → Calendar Accounts → Add Account → Other → Add Subscribed Calendar, then paste:

```
https://raw.githubusercontent.com/PLsergent/lorcana-calendar/main/lorcana.ics
```

## Change what it contains

Edit `config.json` (town, coordinates, radius, league nights) or `extra_events.json`. Saving either file rebuilds the calendar straight away. To rebuild by hand, open Actions → Update calendar → Run workflow.
