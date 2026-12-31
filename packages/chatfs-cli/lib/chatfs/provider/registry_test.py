"""A provider's name and its package differ in one character; this is the map."""

from importlib.util import find_spec

from chatfs.provider.registry import PROVIDERS, module_for


class DescribeModuleFor:
    def it_spells_a_dashed_provider_as_its_package(self):
        assert (
            module_for("claude-ai", "conversation.path_render")
            == "chatfs.provider.claude_ai.conversation.path_render"
        )

    def it_names_a_real_module_for_every_provider(self):
        modules = [module_for(p, "conversation.path_render") for p in sorted(PROVIDERS)]
        assert [m for m in modules if find_spec(m) is None] == []
