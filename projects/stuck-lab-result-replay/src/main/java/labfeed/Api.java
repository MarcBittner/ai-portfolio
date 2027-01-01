package labfeed;

import graphql.ExecutionInput;
import graphql.GraphQL;
import graphql.analysis.MaxQueryComplexityInstrumentation;
import graphql.schema.GraphQLNamedType;
import graphql.schema.idl.RuntimeWiring;
import graphql.schema.idl.SchemaGenerator;
import graphql.schema.idl.SchemaParser;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;

/** The GraphQL API. The schema is in src/main/resources/schema.graphqls. */
final class Api {
    private final GraphQL graphql;

    Api(Incidents incidents) {
        RuntimeWiring wiring = RuntimeWiring.newRuntimeWiring()
                .type("Query", t -> t.dataFetcher("incident", env -> {
                    Incident i = incidents.find(env.getArgument("session"));
                    return i == null ? null : i.view();
                }))
                .type("Mutation", t -> t
                        .dataFetcher("open", env -> {
                            String session = incidents.open(Incident.Fault.valueOf(env.getArgument("fault")), env.getArgument("previous"));
                            Map<String, Object> out = new LinkedHashMap<>();
                            out.put("session", session);
                            out.put("busy", session == null
                                    ? "Another incident is running. This page starts one as soon as a place is free." : null);
                            return out;
                        })
                        .dataFetcher("repair", env -> {
                            Incident i = incidents.find(env.getArgument("session"));
                            if (i == null) {
                                return null;
                            }
                            i.repair();
                            return i.view();
                        }))
                .build();
        graphql = GraphQL.newGraphQL(new SchemaGenerator().makeExecutableSchema(new SchemaParser().parse(schema()), wiring))
                // A mutation weighs so much that a request can carry only one of them.
                .instrumentation(new MaxQueryComplexityInstrumentation(200,
                        (env, children) -> children + ("Mutation".equals(env.getParentType() == null ? "" : ((GraphQLNamedType) env.getParentType()).getName()) ? 120 : 1)))
                .build();
    }

    private static String schema() {
        try (InputStream in = Api.class.getResourceAsStream("/schema.graphqls")) {
            return new String(in.readAllBytes(), StandardCharsets.UTF_8);
        } catch (IOException e) {
            throw new IllegalStateException(e);
        }
    }

    /** One request body in, the GraphQL response out. */
    Map<String, Object> execute(Map<String, Object> request) {
        Object query = request.get("query");
        if (!(query instanceof String text)) {
            return Map.of("errors", java.util.List.of(Map.of("message", "a query is needed")));
        }
        ExecutionInput.Builder input = ExecutionInput.newExecutionInput().query(text);
        if (request.get("variables") instanceof Map<?, ?> variables) {
            Map<String, Object> typed = new LinkedHashMap<>();
            variables.forEach((k, v) -> typed.put(String.valueOf(k), v));
            input.variables(typed);
        }
        return graphql.execute(input.build()).toSpecification();
    }
}
