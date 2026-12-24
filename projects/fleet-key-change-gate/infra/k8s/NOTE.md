# A certificate change in the mesh is not a sensor key change

The mesh gives every pod a short-lived certificate and renews it by itself, long before it ends. Old and
new are both accepted, because trust hangs on the signing authority and not on the single certificate. A pod
that misses a renewal is restarted from here. Nobody outside notices.

A sensor has none of that. Its key is one value on a disk in a customer's network. The gateway knows it or
does not. Nobody here can restart the sensor, and the sensor needs the old key to fetch the new one.

So the mesh may change its certificates at any time, and a sensor key only in two applies with proof in
between. A change of the mesh's *root* is the exception: then old and new must overlap too.
