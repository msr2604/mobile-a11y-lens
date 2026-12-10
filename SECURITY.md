# Security

mobile-a11y-lens reads screenshots and saved screens on your machine. It never touches a
phone. Checks that need a model send the screenshot and the screen's text to Claude. By
default that goes through the Claude Code command (`claude`), signed in to your own
Claude plan, and this tool opens no network connection of its own. With `--backend api`
(or `JOURNEY_BACKEND=api`) the tool itself calls the Anthropic API over the network, with
the key in `ANTHROPIC_API_KEY`; every call is billed to that key's account. That backend
is new: it is tested against a stand-in for the API and is not yet in daily use.
`--no-model` sends nothing anywhere. The screen's text includes what was typed into
fields other than password fields (a search, an email address). Do not judge screenshots
or runs that show secrets you would not share with that service.

## Reporting a problem

Please report a vulnerability privately through GitHub: the repository's **Security** tab,
then **Report a vulnerability**. Do not open a public issue for it.

Useful to include: what you ran, what happened, and what should have happened. Examples of
what counts:

- a password, token or other secret ending up in the output or in a model call it should
  not be in
- reading or writing files outside the picture, screen or run folder it was given
- a crafted screenshot, screen file or run folder making it run a command

You will get an answer within a week. Fixes are released as soon as they are ready, and
the reporter is credited unless they prefer not to be.

## Supported versions

Only the latest release is supported.
