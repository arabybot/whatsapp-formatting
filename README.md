# WhatsApp Formatting

Write WhatsApp messages in [Sublime Text](https://www.sublimetext.com/) 4: turn Markdown into
WhatsApp's own marks, see the message before you send it, and find the marks that will not work.

![A message in Sublime Text, coloured by its marks, with the preview of the message beside it.](docs/preview.png)

Everything happens on your computer. The package sends nothing, to WhatsApp or to anyone else.

## Convert Markdown

Answers from an AI assistant, release notes and documents come as Markdown, and in a chat
`**bold**` stays full of stars. **WhatsApp: Convert Markdown** rewrites the selection, or the whole
file:

| Markdown | WhatsApp |
|---|---|
| `**bold**`, `*italic*`, `~~gone~~` | `*bold*`, `_italic_`, `~gone~` |
| `# Heading` | `*Heading*` |
| `[shop](https://example.com)` | `shop (https://example.com)` |
| `* point`, `1) step`, `- [x] done` | `- point`, `1. step`, `- ☑ done` |
| lines wrapped at 80 characters | one line for each paragraph |
| tables | one line for each row |

Code and web addresses stay as they are.

## See it

**WhatsApp: Preview** opens the message beside the text and follows while you type. For Arabic and
other languages that run from right to left use **WhatsApp: Preview in Browser**, because Sublime
Text draws them from left to right.

## Check it

**WhatsApp: Check Message** underlines what readers would see as stray signs, with a link that
repairs it: a space inside the marks, `**two stars**`, headings and links from Markdown, and a text
over 4,096 characters.

**WhatsApp: Check Template Body** adds the reasons for which Meta
[refuses a template](https://developers.facebook.com/documentation/business-messaging/whatsapp/templates/overview):

- variables that do not go up one by one from `{{1}}`, or named ones that are there twice
- brackets that do not match, and `#`, `$` or `%` inside them
- a variable at the very beginning or the very end
- more than 1,024 characters

## Write it

- **WhatsApp: Bold**, **Italic**, **Strikethrough**, **Code** and **Monospace** put the marks around
  the selection or the word, and take them away again. Spaces at the edge stay outside.
- **WhatsApp: Copy as wa.me Link** copies a link that opens a chat with the text already written.
- Files that end in `.whatsapp` get colours for all marks and variables, and their length in the
  status bar. For any other text choose the syntax **WhatsApp Message**.

The package sets no key bindings. If you want some:

```json
{ "keys": ["ctrl+alt+b"], "command": "whatsapp_mark", "args": { "kind": "bold" },
  "context": [{ "key": "selector", "operand": "text.whatsapp" }] },
{ "keys": ["ctrl+alt+w"], "command": "whatsapp_convert_markdown" }
```

## Without the editor

The same work in the browser, on a phone too:
[text formatter](https://arabybot.com/tools/whatsapp-text-formatter?lang=en),
[template checker](https://arabybot.com/tools/whatsapp-template-checker?lang=en),
[link and QR code](https://arabybot.com/tools/whatsapp-link-generator?lang=en).

## Install

Through [Package Control](https://packagecontrol.io/): **Package Control: Install Package**, then
**WhatsApp Formatting**. Or clone this repository into the folder that **Preferences › Browse
Packages…** opens, under the name `WhatsApp Formatting`.

## Tests

The rules run on Python 3.8 and 3.14, the two versions that Sublime Text brings, and the commands
and the syntax inside Sublime Text on Linux, macOS and Windows. When WhatsApp shows something
differently from the preview, please
[open an issue](https://github.com/arabybot/whatsapp-formatting/issues) with the text.

Made by [ArabyBot](https://arabybot.com/?lang=en), a business messaging platform from Cairo and a
Meta Business Partner. The package is not a product of WhatsApp or Meta, and their names belong to
them. The code was written with the help of Claude and is tested as described above. MIT licence.
