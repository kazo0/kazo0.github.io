---
title: "The Tools That Arrive Late"
category: uno-general
header:
  teaser: /assets/images/late-tools/hero.png
  og_image: /assets/images/late-tools/hero.png
tags: [agents, ai, dotnet, microsoft-extensions-ai, prompt-caching, tools, uno-platform, uno, unoplatform]
---

In my [three primitives post]({% post_url 2026-12-05-three-primitives %}), there's one throwaway line in the prompt caching section: keep the tool list identical on every request, because adding a tool mid-conversation re-pays the whole conversation. "Which is exactly one of the mistakes that bit us in the ass at one point."

I figured that one deserved its own story. This is the first of the war stories from the talk, and it's a good one, because we made the mistake, wrote it down as a law of nature, and moved on.

## The Order That Matters

In the last post I listed the cached prefix in three parts:

1. **System:** your standing instructions.
2. **Tools:** every tool you register, serialized to a JSON schema.
3. **Messages:** the conversation so far.

I also said providers differ in the details, and for this story one detail is everything: where the tool list sits. [Anthropic][anthropic-caching] caches tools, then system, then messages, and a change at one level invalidates that level and everything after it. Our provider puts the tool list first in the request too. So a change to the tool list re-pays your system prompt and every message behind it.

Hold on to that. It's the whole story.

## The Tools We Didn't Know About

[Uno Platform Studio][unoplatform-studio] previews the app it's generating while it works. And the running app can publish tools of its own. Today those come from [Hot Design][hot-design]: switch the preview's theme, change the form factor, take a screenshot of a page, that kind of thing.

The catch is when those tools exist. They only show up once there's an app running. They change when the app reloads, and they vanish when it closes. So they appear somewhere in the middle of a generation, long after the conversation started.

The obvious move is to add them to the tool list when they show up. So that's what we did. (Our very first attempt didn't even reach the model, but that's a story for another day.)

We weren't completely naive about it. We knew the tool list was part of the cache key, so we sorted the app's tools to the END of the list. The thinking was that the built-in tools at the front would stay byte-identical and stay cached, and only the new bit at the end would cost anything.

There was still a cost when the app's tools showed up, and we knew it. So we wrote it down in our design record as "accepted, inherent to a dynamic tool surface."

Inherent. Nothing to be done. Very official.

## The Trace

Then we traced one real generation run, request by request.

The app's tools arrived at the seventh request. That request re-sent the entire prompt with nothing read from the cache. Full price.

And the run never called a single one of the new tools. Zero out of ten.

So we re-paid the entire prompt to hand the model ten tools it never touched. AWESOME.

<figure>
    <a href="/assets/images/late-tools/late-tools-trace.png" class="image-popup"><img class="align-center" src="/assets/images/late-tools/late-tools-trace.png" alt="Requests drawn as bars of tool schemas, system prompt and messages, in our provider's request order. Request 1 is processed fresh. On requests 2 to 6, everything the previous request sent comes from the cache and only the new part is processed fresh. On request 7 the app's tools are appended at the end of the tool block, and the whole request is re-paid: the tool schemas, the new app tools, the system prompt and every message, with nothing read from the cache. Below it: 0 of 10 app tools called for the rest of the run."/></a>
    <figcaption><em>Sorting the app's tools to the end of the list didn't help. The end of the tool block is still the start of the prompt.</em></figcaption>
</figure>

Why didn't sorting them to the end save us? Go back to where the tool list sits. For our provider it comes first in the request, so the end of the tool block is still the START of the prompt. At best, sorting could protect the built-in schemas in front of the new tools. The system prompt and the entire conversation sat behind them, and all of it got re-paid.

That was the moment "inherent" stopped being true. It was a design choice we hadn't finished making.

## The Fix: Stop Changing the List

The fix sounds almost too simple. If a tool can show up mid-conversation, it doesn't belong in the tool list.

Instead, the agent always gets the same two tools, from the first request to the last, whether an app is running or not:

1. One that lists what the running app offers right now.
2. One that calls a listed tool by name.

Here's a sketch of the idea with Microsoft.Extensions.AI. The catalogue type is made up, but the shape is the point:

```csharp
AITool[] appTools =
[
    AIFunctionFactory.Create(
        () => catalogue.Describe(),
        "list_app_tools",
        "Lists the tools the previewed app offers right now, with each tool's input schema."),

    AIFunctionFactory.Create(
        (string name, JsonElement arguments, CancellationToken cancellationToken) =>
            catalogue.InvokeAsync(name, arguments, cancellationToken),
        "call_app_tool",
        "Calls one tool from list_app_tools by its exact name. Pass {} as arguments if it takes none."),
];
```

Not much to it! The catalogue behind those two can change as often as it likes. Their schemas never do.

The nice part is where the list of app tools ends up. It comes back as a tool result, and tool results land at the end of the conversation. That's the one place in the request where new bytes are cheap, because nothing comes after them. The prefix doesn't move at all.

<figure>
    <a href="/assets/images/late-tools/list-call-pair.png" class="image-popup"><img class="align-center" src="/assets/images/late-tools/list-call-pair.png" alt="The same request layout with two fixed tools, list and call, inside the tool block from the very first request, before any app is running. When the app starts, the agent calls list and the listing comes back as a tool result at the end of the messages, processed fresh while everything before it stays cached. On the next request the agent calls an app tool through call, and only that call and its result are new. The tool block is the same on every request, so it has one hash."/></a>
    <figcaption><em>The app's tools arrive as a tool result, at the end of the conversation. The tool block never changes.</em></figcaption>
</figure>

A few details made this work in practice:

- The listing answers honestly in every state: tools available, switched off, no app running, the app offers none, or the app is still starting. That last one tells the model to carry on rather than poll.
- The call tool does what the provider used to do for free: exact name matching, a check of the arguments against the tool's published schema, and one error that names every problem and hands back the schema. An unknown name gets the list of names that do exist.
- Sub-agents get the same pair, so their tool list still matches the parent's. The one app tool a sub-agent isn't allowed to use gets refused when it's called. Before, we filtered it out of their list, which was a difference in the prefix.
- Users never see the indirection. Tool cards and transcripts show the app tool that actually ran, not `call_app_tool`.

And we got to delete things, which is always my favorite part. A per-run tool provider, a sync between turns, a last-known-good copy of the list, and a three-strikes rule for dropping it. All of that machinery existed purely to limit the cache damage of a list that kept changing.

## The Guard

This is the part I'd steal for your own agents. We added a small chat-client wrapper to the pipeline that hashes the tool list on every request and logs a warning the moment it changes:

```csharp
public sealed class ToolListWatchChatClient(IChatClient innerClient, ILogger logger)
    : DelegatingChatClient(innerClient)
{
    private string? _lastHash;

    public override Task<ChatResponse> GetResponseAsync(
        IEnumerable<ChatMessage> messages,
        ChatOptions? options = null,
        CancellationToken cancellationToken = default)
    {
        Check(options);
        return base.GetResponseAsync(messages, options, cancellationToken);
    }

    public override IAsyncEnumerable<ChatResponseUpdate> GetStreamingResponseAsync(
        IEnumerable<ChatMessage> messages,
        ChatOptions? options = null,
        CancellationToken cancellationToken = default)
    {
        Check(options);
        return base.GetStreamingResponseAsync(messages, options, cancellationToken);
    }

    private void Check(ChatOptions? options)
    {
        var tools = options?.Tools ?? [];
        string text = string.Join('\n', tools.Select(t =>
            $"{t.Name}|{t.Description}|{(t as AIFunctionDeclaration)?.JsonSchema.GetRawText()}"));
        string hash = Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(text)))[..12];

        if (_lastHash is not null && _lastHash != hash)
        {
            logger.LogWarning(
                "Tool list changed ({Old} -> {New}). The next request re-pays the whole prompt.",
                _lastHash, hash);
        }

        _lastHash = hash;
    }
}
```

It's the same pattern as the `CacheReportingChatClient` from the last post, just watching the other end of the problem. Register it after `UseFunctionInvocation()` in the builder so it sits inside the tool loop and sees every round trip. This sketch keeps one hash per client instance, so give each agent its own. We also have a test that drives the real agent through an app starting, its tools changing, and the app closing, and asserts there was exactly one hash the whole way through.

## The Bill

Nothing's free, so here's what this cost us.

First, the provider used to enforce each app tool's schema while the model was writing the call. Behind the pair, it can't, since the model is just filling in a name and a blob of arguments. So argument mistakes are possible now, and our call tool's argument check is the safety net.

That showed up in the very first live run. The model sent a number where the screenshot tool wanted text. The check caught it, handed back the schema, and we fixed the instruction that names the call. So the safety net works, and we needed it right away.

Second, every listing spends a couple of thousand tokens of conversation. Our own estimate is that the pair comes out ahead as long as the agent lists the app's tools only a few times per run. That's an estimate, though, not a measurement.

And to be honest about the numbers: the evidence we have after the change is stability, not savings. One traced run made 74 requests on a single tool-list hash across two app reloads. That run happened to call no app tools at all (other runs did), so it proves the list stays put, not that the tools get used. Those runs were also all made before the final version of the change landed. We don't have a clean before-and-after cost number, so I'm not going to make one up.

This also only covers the previewed app's tools. Our built-in tools are still ordinary entries in the list, because they're there from the very first request anyway.

## Conclusion

The part that still gets me is how confidently we wrote down "inherent." One trace later, it wasn't. If you've got something in your own records that says a cost is just the price of doing business, it might be worth putting a trace on it.

And if your agent has tools that can show up mid-conversation, keep them out of your tool list. Give the model a fixed way to ask for them instead, and put a hash on that list so you find out the moment it changes.

Catch you in the next one :wave:

[anthropic-caching]: https://platform.claude.com/docs/en/build-with-claude/prompt-caching
[unoplatform-studio]: https://platform.uno/studio
[hot-design]: https://platform.uno/hot-design/

{% include links.md %}
