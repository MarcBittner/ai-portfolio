package gate

private const val NOTE = "Sketch generated from your rules. Not compiled against an AOSP tree."

private fun permission(e: Effect) = "com.example.permission.AGENT_${e.name}"

fun emit(policy: Policy): Map<String, String> {
    val offered = CAPABILITIES.filter { policy.rule(it.id) != Rule.DENY }
    val aidl = buildString {
        appendLine("// $NOTE")
        appendLine("package com.example.agent;\n")
        appendLine("interface IAgentActions {")
        offered.forEach { appendLine("    ActionResult ${it.id}(in ActionRequest request);") }
        appendLine("}")
    }
    val manifest = buildString {
        appendLine("<!-- $NOTE -->")
        offered.map { it.effect }.distinct().forEach {
            appendLine("<permission android:name=\"${permission(it)}\"")
            appendLine("    android:protectionLevel=\"signature|privileged\" />")
        }
    }
    val service = buildString {
        appendLine("// $NOTE")
        appendLine("class AgentActionsService(private val context: Context, private val gate: Gate) : IAgentActions.Stub() {")
        offered.forEach {
            appendLine("    override fun ${it.id}(request: ActionRequest): ActionResult {")
            appendLine("        context.enforceCallingPermission(\"${permission(it.effect)}\", null)")
            appendLine("        return gate.run(Binder.getCallingUid(), \"${it.id}\", request)")
            appendLine("    }")
        }
        appendLine("}")
    }
    val sepolicy = """
        # $NOTE
        type agent_action_service, system_api_service, system_server_service, service_manager_type;
        allow system_app agent_action_service:service_manager find;
        allow priv_app agent_action_service:service_manager find;
        neverallow untrusted_app_all agent_action_service:service_manager find;
    """.trimIndent() + "\n"
    return linkedMapOf("IAgentActions.aidl" to aidl, "permissions.xml" to manifest, "AgentActionsService.kt" to service, "agent_actions.te" to sepolicy)
}
