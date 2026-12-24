var ServerLifecycle = Class.create();
ServerLifecycle.prototype = {
    initialize: function() {},

    statusChanged: function(server) {
        if (server.operational_status == '6') {
            var call = new sn_ws.RESTMessageV2('Monitoring', 'remove_host');
            call.setStringParameterNoEscape('host', server.name);
            call.execute();
        }
    },

    type: 'ServerLifecycle'
};
