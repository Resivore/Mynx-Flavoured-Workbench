package com.crispytwig.naturalist.startup;
import com.google.gson.JsonParser;
import org.junit.jupiter.api.Test;
import java.nio.file.*;
import static org.junit.jupiter.api.Assertions.*;
/** The accepted content cull removed MonsterMixin; sleep changes must not restore that global hook. */
class MonsterMixinDescriptorTest {
    @Test void retiredMonsterMixinStaysAbsent() throws Exception {
        assertNull(getClass().getResourceAsStream("/com/crispytwig/naturalist/mixin/MonsterMixin.class"));
        var config=JsonParser.parseString(Files.readString(Path.of(System.getProperty("naturalist.stagedResources"),"naturalist.mixins.json"))).getAsJsonObject();
        assertFalse(config.getAsJsonArray("mixins").asList().stream().anyMatch(n->n.getAsString().equals("MonsterMixin")));
    }
}
