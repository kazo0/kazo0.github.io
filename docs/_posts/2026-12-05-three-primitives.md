---
title: "Three Primitives for Building Agents in .NET"
category: ai
header:
  teaser: /assets/images/three-primitives/hero.png
  og_image: /assets/images/three-primitives/hero.png
tags: [agents, ai, dotnet, microsoft-extensions-ai, prompt-caching]

---

I've been working on a new talk recently and I've been lucky enough to be able to present its first iteration a couple of times these past few months. It's a tour of the agent harness behind [Uno Platform Studio][unoplatform-studio], the agent that builds .NET apps and is itself .NET. It runs both in your browser and on your desktop. By "harness" I mean everything we add around the model: the code that turns a chat API into an agent that actually builds apps.

Most of that talk is war stories. Workflow graphs, a router we designed and never shipped, and a skills system we built and then deleted. But none of it lands unless the room shares the same vocabulary first, so the talk opens with a short prelude on three primitives that everything else leans on. If you're not a .NET developer: each concept transfers. The framework names are the only things that don't.

## Primitive 1: `IChatClient` Is the `HttpClient` of LLMs

The first one is an analogy .NET folks should immediately recognize. [Microsoft.Extensions.AI][meai-docs] (I'll call it MEAI) gives you `IChatClient`, one interface for talking to any model family. Whatever SDK you use, you bridge it in once and the rest of your code only ever sees `IChatClient`:

```csharp
IChatClient client = new OpenAIClient(key)
    .GetChatClient(model)
    .AsIChatClient();
```

The part that really matters is the second half of the analogy. Just like `HttpClient` has its `DelegatingHandler` chain, `IChatClient` has `DelegatingChatClient`. You wrap a client in another client and you get middleware. Telemetry is a decorator. So is tool calling, which we'll get to in a second:

```csharp
IChatClient client = new OpenAIClient(key)
    .GetChatClient(model)
    .AsIChatClient()
    .AsBuilder()
    .UseOpenTelemetry()
    .UseFunctionInvocation()
    .Build();

ChatResponse response = await client.GetResponseAsync("Explain IChatClient in one sentence.");
Console.WriteLine(response.Text);
```

The order of those `Use` calls is the order of the pipeline, first one outermost. Each position in that chain is a decision with a reason behind it, and moving one changes what the others see.

The builder is only a convenience, though. Each `Use` call wraps the client below it, so you can build the same pipeline with plain constructors:

```csharp
IChatClient inner = new OpenAIClient(key)
    .GetChatClient(model)
    .AsIChatClient();

IChatClient client = new OpenTelemetryChatClient(
    new FunctionInvokingChatClient(inner));
```

Written this way, the order reads inside out: the deepest wrapper sits closest to the model, and the outermost one is the client you call. Uno Platform Studio builds its own, much longer chain like this, partly because it holds on to some of the layers it creates. Both styles produce the same pipeline, so use whichever reads better to you.

<figure>
    <a href="/assets/images/three-primitives/chat-client.png" class="image-popup"><img class="align-center" src="/assets/images/three-primitives/chat-client.png" alt="Two pipelines side by side. On the HTTP side: HttpClient, a logging DelegatingHandler, a retry DelegatingHandler, your own DelegatingHandler, HttpClientHandler, then any HTTP server. On the Microsoft.Extensions.AI side, step for step: IChatClient, UseOpenTelemetry, UseFunctionInvocation, your own DelegatingChatClient, the AsIChatClient bridge to the provider SDK, then any model."/></a>
    <figcaption><em>Same shape, new payload. If you've written a <code>DelegatingHandler</code>, you already know how to write chat middleware.</em></figcaption>
</figure>

## Primitive 2: An Agent Turn Is a Tool Loop

Some quick definitions first

1. A tool is a C# method you hand to the model, described to it by a name and a JSON schema. The model can't run anything itself. Instead of answering, it replies with "please call `WriteFile` with these arguments." Your code runs the method, sends the result back, and the model continues.

2. By turn I mean everything between the user's initial message and the agent's final answer. Each trip to the model inside it is a round trip, and the tool loop is what keeps making those trips.

You may find other places that define a "turn" as each model call, but they are wrong and I am right. So we'll stick with this definition throughout.

With MEAI, the tool is just a method and an attribute:

```csharp
[Description("Writes a file to the project and returns a status message.")]
string WriteFile(string path, string contents)
{
    File.WriteAllText(path, contents);
    return $"Wrote {contents.Length} characters to {path}";
}

ChatOptions options = new() { Tools = [AIFunctionFactory.Create(WriteFile, name: "WriteFile")] };
```

Not much to it!

The loop itself comes from that `UseFunctionInvocation()` call earlier, which adds a `FunctionInvokingChatClient` to the pipeline. The model asks for a tool call, the client invokes your method, the result goes back to the model, and it repeats until the model answers with plain text, at which point the turn is complete.

<figure>
    <a href="/assets/images/three-primitives/tool-loop.png" class="image-popup"><img class="align-center" src="/assets/images/three-primitives/tool-loop.png" alt="The tool loop inside FunctionInvokingChatClient: a user prompt goes to the model, the model asks for a tool call, your C# method runs, the result is appended to the history and the whole history goes back to the model, repeating until the model answers with final text. Beside it, one example turn for build me a page takes six round trips: ReadFile, WriteFile, Build with errors, WriteFile with the fix, Build succeeded, then the final text."/></a>
    <figcaption><em>One turn, many round trips. Every lap around the loop is a full request.</em></figcaption>
</figure>

So "build me a page" is never one request. The model asks to read a file, then write one, then build, then read the build errors, then fix them, and around we go. One turn can easily be dozens of round trips.

And here's the part that spices things up a bit: the API is STATELESS. The model remembers nothing between calls. Every one of those round trips re-sends the entire conversation from byte zero: the system prompt, every tool schema, every message so far.

You can see it right in the MEAI docs' [own chat loop][ichatclient-docs], where you keep the history yourself and pass the whole thing every time:

```csharp
List<ChatMessage> history = [];
while (true)
{
    history.Add(new(ChatRole.User, Console.ReadLine()));

    ChatResponse response = await client.GetResponseAsync(history, options);
    Console.WriteLine(response);

    history.AddMessages(response);
}
```

`FunctionInvokingChatClient` does the same thing inside a single turn. Every tool result gets appended, and the whole list goes back up.

Most importantly, you pay per token. Every single time. Now, if only there was some way to make the repeated parts of the request nearly free...

<small><em>Man, I love a good segue</em></small>

## Primitive 3: The Cached Prefix Pays for Everything

The third primitive isn't even code. It's economics.

If every request re-sends everything, and you pay per token every time, the bill grows with every round trip of every turn. The thing that saves you is prompt caching: providers cache the byte-identical prefix of a request, and reading a cached prefix is much cheaper (and faster) than processing it from scratch.

The prefix has three parts:

1. **System:** your standing instructions.
2. **Tools:** every tool you register is serialized to a JSON schema and travels with every single request. This one is easy to forget about.
3. **Messages:** the conversation so far.

<figure>
    <a href="/assets/images/three-primitives/cached-prefix.png" class="image-popup"><img class="align-center" src="/assets/images/three-primitives/cached-prefix.png" alt="Three consecutive requests drawn as bars of system prompt, tool schemas and messages. On round trips 2 and 3, everything the previous request already sent is a byte-identical prefix and comes from the cache, and only the new tool call and result are processed fresh. Below them, the same third request with one byte changed at the top of the system prompt re-pays everything after that byte."/></a>
    <figcaption><em>Append to the end and the prefix stays cached. Change one byte at the top and you pay for all of it again.</em></figcaption>
</figure>

Providers differ in the details. [Anthropic][anthropic-caching] caches tools, then system, then messages, and a change at one level invalidates that level and everything after it. [OpenAI][openai-caching] needs the entire rendered prefix to match, and even calls out the ordering of your tools as part of it. Either way, a stable prefix is nearly free, and one shifted byte re-pays everything after it.

That's why so many decisions in our harness look the way they do:

- **Stable instructions.** No timestamps or per-request values at the top of the system prompt. Anything dynamic goes at the end.
- **Byte-stable catalogues.** If you inject a list of anything into the prompt, it gets generated in the same order every time.
- **Tool-list identity.** Same tools, same descriptions, same order, on every request. Adding a tool mid-conversation re-pays the whole conversation.[^lesson]
- **Append-only history.** Rewriting an old message, even just to "clean it up," throws away the cache for everything after it.

You can see it for yourself. The response tells you how much of each request came out of the cache, through `UsageDetails.CachedInputTokenCount`. A tiny piece of middleware shows it on every round trip:

```csharp
public sealed class CacheReportingChatClient(IChatClient innerClient)
    : DelegatingChatClient(innerClient)
{
    public override async Task<ChatResponse> GetResponseAsync(
        IEnumerable<ChatMessage> messages,
        ChatOptions? options = null,
        CancellationToken cancellationToken = default)
    {
        ChatResponse response = await base.GetResponseAsync(messages, options, cancellationToken);

        if (response.Usage is { } usage)
        {
            Console.WriteLine($"input: {usage.InputTokenCount}, cached: {usage.CachedInputTokenCount}");
        }

        return response;
    }
}
```

Put it inside the tool loop so it sees each round trip, not just the end of the turn:

```csharp
IChatClient client = new OpenAIClient(key)
    .GetChatClient(model)
    .AsIChatClient()
    .AsBuilder()
    .UseFunctionInvocation()
    .Use(inner => new CacheReportingChatClient(inner))
    .Build();
```

I only overrode `GetResponseAsync` to keep it short, so a real one would handle `GetStreamingResponseAsync` too. `CachedInputTokenCount` is also a fairly recent addition to MEAI, so make sure you're on a current version.

Now change one character at the top of your system prompt between turns and watch that cached number fall off a cliff. It's the fastest way I know to get a team to stop treating the cache as a nice-to-have.

## Conclusion

So that's the prelude to building an agent harness! Everything else in the talk (the workflow graphs, the router that never shipped, the skills system we deleted, the never-ending saga that is context engineering) is what happened next. If you'd like those war stories written up too, let me know!

Catch you in the next one :wave:

[^lesson]: Which is exactly one of the mistakes that bit us in the ass at one point.

[meai-docs]: https://learn.microsoft.com/dotnet/ai/microsoft-extensions-ai
[ichatclient-docs]: https://learn.microsoft.com/dotnet/ai/ichatclient
[anthropic-caching]: https://platform.claude.com/docs/en/build-with-claude/prompt-caching
[openai-caching]: https://developers.openai.com/api/docs/guides/prompt-caching
[unoplatform-studio]: https://platform.uno/studio

{% include links.md %}
