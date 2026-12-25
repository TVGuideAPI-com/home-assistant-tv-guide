# TV guide for Home Assistant

What is on now and next on the TV channels you choose, on your Home Assistant dashboard. Each channel is a calendar too, so the lights can dim or a speaker can call everyone in five minutes before a programme starts.

The listings come from the [TV Guide API](https://tvguideapi.com), with channels in 189 countries.

[TV Guide API](https://tvguideapi.com) · [Get a key](https://tvguideapi.com/account) · [Plans](https://tvguideapi.com/pricing) · [Documentation](https://tvguideapi.com/documentation) · [Support](https://tvguideapi.com/support)

> **Which key you need.** What is on now and the days ahead need the [Live plan](https://tvguideapi.com/pricing). A free key reads yesterday only, so this integration does not take one.

## Contents

- [Install](#install)
- [Set it up](#set-it-up)
- [What you get](#what-you-get)
- [Put it on a dashboard](#put-it-on-a-dashboard)
- [Do something before a programme starts](#do-something-before-a-programme-starts)
- [How often it reads the guide](#how-often-it-reads-the-guide)
- [Questions](#questions)

## Install

**With HACS**

1. Open HACS, then the menu in the corner, then Custom repositories.
2. Add `https://github.com/TVGuideAPI-com/home-assistant-tv-guide` with the type Integration.
3. Find TV Guide in HACS and download it.
4. Restart Home Assistant.

[Open this repository in HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=TVGuideAPI-com&repository=home-assistant-tv-guide&category=integration)

**By hand**

Copy the folder [`custom_components/tvguideapi`](custom_components/tvguideapi) into the `custom_components` folder beside your `configuration.yaml`, and restart Home Assistant.

It works with Home Assistant 2025.2 and newer, and installs nothing else.

## Set it up

1. Go to Settings, Devices & services, Add integration, and choose TV Guide.
2. Paste your key from [your account](https://tvguideapi.com/account).
3. Type part of a channel's name, tick the channels you want, and look for more if you like.

To add or remove channels later, press Configure on the integration.

## What you get

For a channel called BBC One:

| Entity | What it says |
|---|---|
| `sensor.tv_guide_bbc_one` | The title of what is on now. Its picture is the programme's, or else the channel's logo |
| `calendar.tv_guide_bbc_one` | Every programme of the next two days, as events |

The sensor has these attributes:

| Attribute | |
|---|---|
| `start`, `end` | When the programme on now began and ends |
| `episode`, `description` | Season, number, name and text, where they are known |
| `new`, `repeat` | Whether it is a first showing or a repeat |
| `next_title`, `next_episode`, `next_start` | What comes after it |

## Put it on a dashboard

A Markdown card with now and next for a few channels:

```yaml
type: markdown
title: On TV
content: |
  {% for s in ['sensor.tv_guide_bbc_one', 'sensor.tv_guide_itv1'] %}
  **{{ state_attr(s, 'friendly_name') }}**: {{ states(s) }}
  until {{ as_local(state_attr(s, 'end')).strftime('%H:%M') if state_attr(s, 'end') }}, then {{ state_attr(s, 'next_title') }}
  {% endfor %}
```

For the whole evening, use the Calendar card and pick your channels' calendars.

## Do something before a programme starts

There is a blueprint for it: [import it into Home Assistant](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2FTVGuideAPI-com%2Fhome-assistant-tv-guide%2Fblob%2Fmain%2Fblueprints%2Fautomation%2Ftvguideapi%2Fbefore_a_programme.yaml). Choose the channel, part of the title, how long before, and what to do.

Or write it yourself. This sends a message five minutes before the news:

```yaml
triggers:
  - trigger: calendar
    entity_id: calendar.tv_guide_bbc_one
    event: start
    offset: "-00:05:00"
conditions:
  - condition: template
    value_template: "{{ 'news' in trigger.calendar_event.summary | lower }}"
actions:
  - action: notify.notify
    data:
      message: "{{ trigger.calendar_event.summary }} starts in five minutes"
```

## How often it reads the guide

Every three hours, two days ahead, with one call for up to 20 channels. That is about 8 calls a day. The sensors change by themselves at the minute a programme starts, with no call at all. If a read fails, what is already here is used until the next one works.

It uses [`GET /v1/guide`](https://tvguideapi.com/documentation/guide) for the listings, [`GET /v1/channels/search`](https://tvguideapi.com/documentation/channels-search) to find channels and [`GET /v1/usage`](https://tvguideapi.com/documentation/usage) to check a key.

## Questions

**Can it change the channel on my TV?** Not by itself. It says what is on and when. An automation can use that to switch your TV through its own integration.

**The wrong hour is shown.** Times are kept in UTC and shown in the time zone set in Home Assistant, under Settings, System, General.

**A channel shows Unknown.** Nothing is listed for this moment, such as when a channel is off the air at night. If it stays that way, tell us on the [support page](https://tvguideapi.com/support).

**Is my key safe?** It is kept in Home Assistant with your other integrations, and sent only to the TV Guide API.

**I use Kodi, Jellyfin or Plex.** The [XMLTV guide](https://github.com/TVGuideAPI-com/xmltv-guide) writes a guide file for those.

**Something else is wrong.** Open an [issue](https://github.com/TVGuideAPI-com/home-assistant-tv-guide/issues), without your key in it.

## Licence

The code is MIT licensed, see [LICENSE](LICENSE). The listings are under the [API's terms](https://tvguideapi.com/terms).
