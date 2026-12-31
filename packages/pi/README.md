# zer0dex for Pi

**Give your agent long-term memory without loading every note into its context.**

Was Atlas cleared for production, or just staging? Run `/zer0dex`, preview up to three matches and choose one short excerpt. It lands in an **unsent draft**. Add your question, edit the quote or discard it.

![Pi shows a retrieved Atlas staging decision. Back to matches is selected by default. Putting the excerpt in the editor is a separate choice.](https://raw.githubusercontent.com/hermes-labs-ai/zer0dex/main/packages/pi/preview.png)

*Illustrative preview. The starter note records only the staging target. Check extra details such as dates and owners against the original.*

## Install the Pi extension

Use [Pi](https://pi.dev/) in an interactive terminal with Node.js 22.19 or later and a running local zer0dex server. Tested with Pi 1.12.0 and zer0dex 0.1.4. Pi provides the terminal UI.

**Already using zer0dex?** Keep your store and server. Review the [extension code](https://github.com/hermes-labs-ai/zer0dex/blob/main/packages/pi/extension.js) before installing. Pi extensions run with your user permissions.

Install **one copy** of the extension. To install from npm, run:

```sh
pi install npm:@hermes-labs/zer0dex-pi
```

To install from source instead, run:

```sh
git clone --depth 1 https://github.com/hermes-labs-ai/zer0dex.git
pi install ./zer0dex/packages/pi
```

Keep that checkout in place. Pi loads the extension directly from it. If you already have a checkout with this extension, run `pi install ./packages/pi` from the repository root.

**Need a first store?** The [zer0dex quickstart](https://github.com/hermes-labs-ai/zer0dex#try-it-locally) seeds a Project Atlas note using Python 3.11 or 3.12, Ollama and two local models (`nomic-embed-text` and `mistral:7b`). Allow time for the model downloads. Set `MEM0_TELEMETRY=false` before setup to disable Mem0 usage reporting.

## Try one decision

1. In the directory where you seeded your notes, run `zer0dex status`. If the server is stopped, run `zer0dex serve` there and leave it open.
2. Start `pi` in your project. Run `/zer0dex` on its own. In the search dialog, type `Project Atlas deployment` or a project and topic from your own notes.
3. Pick a match. Results appear in server order. With the example note, look for **staging**. Check it against the source. Extraction can change details and saved memories can go stale.
4. The preview defaults to **Back to matches**. If the whole quote does not fit, enlarge the terminal. Press **Esc** to leave without drafting. To use the quote, move down to **Put this excerpt in the editor** and press **Enter**.
5. Add a question such as “Which deployment checks still need confirmation?” Review the draft before sending it to your configured model.

If the results are empty, check the memory count and try a more specific phrase. For a different local port, start Pi with `ZER0DEX_PORT=18421 pi` and check the destination in the dialog before searching.

## What leaves your terminal

- Each search sends only your phrase and a limit of three to `POST /query` on `127.0.0.1:18420` by default. The extension uses no redirects, proxies, remote fallback, telemetry or model calls. It never reads project files or adds memories.
- The search takes 3–256 characters. The client stops after five seconds or 64 KiB of response data. Each excerpt is limited to 240 characters before quoting. Whitespace is normalized and a trailing `…` marks clipping.
- The extension registers a terminal command only. The search and matches stay out of model messages. Pi, trusted extensions and terminal recording software may see what you type or display. Sending the draft shares the chosen text with your configured provider and can save it in session history.
- Use a trusted local server. Any local process can listen on the port, and the server can use a remote Ollama endpoint. Set `MEM0_TELEMETRY=false` before starting zer0dex to disable Mem0’s own usage reporting. See the [security policy](https://github.com/hermes-labs-ai/zer0dex/blob/main/SECURITY.md#trust-boundaries).

[Explore the index and retrieval design](https://github.com/hermes-labs-ai/zer0dex#how-the-two-layers-work) · [HTTP API](https://github.com/hermes-labs-ai/zer0dex/blob/main/docs/http.md) · [Hermes Labs](https://hermes-labs.ai)
