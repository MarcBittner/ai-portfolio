// Written by scripts/make-sample.mjs. Everything in it is invented.
export const SAMPLE = {
  people: `Person,Skill,Hours a week,Kind,Rate,Last week
Integration engineer,Integration,32,employee,98,
Integration contractor,Integration,32,contractor,155,6
Developer 1,Development,32,employee,104,
Developer 2,Development,32,employee,92,
Developer 3,Development,32,employee,88,
Agency developer,Development,32,contractor,140,
Platform admin 1,Configuration,32,employee,78,
Platform admin 2,Configuration,32,employee,74,
Platform admin 3,Configuration,32,employee,70,
Release manager,Test and release,32,employee,90,
Test analyst,Test and release,32,employee,72,
`,
  work: `Code,Name,State,Live week,Must land,Due week,Value a week,Shortest weeks,After,Needs
P-17,Mobile clock-in for caregivers,shipped,2,,,,,,
P-18,Referral partner portal,shipped,7,,,,,,
P-21,Visit verification file in the new state format,open,,yes,7,0,5,,Integration 200; Configuration 20; Test and release 60
P-22,Access clean-up from the audit finding,open,,yes,10,0,4,,Configuration 160; Development 80; Test and release 40
P-23,Open shift offers by text message,open,,no,7,14000,4,,Development 180; Integration 30; Test and release 50
P-24,Client intake on one screen,open,,no,11,9000,6,,Development 220; Configuration 150; Test and release 70
P-25,Payer eligibility check before the first visit,open,,no,10,11000,3,,Integration 90; Development 90; Test and release 40
P-26,Caregiver credential reminders,open,,no,7,5000,3,,Configuration 70; Development 40; Test and release 20
P-27,New look for the scheduler screen,open,,no,11,4000,6,,Development 320; Configuration 60; Test and release 60
P-28,Branch margin report,open,,no,13,3000,3,P-25,Development 90; Configuration 50
`,
  log: `Week,Person,Charged to,Ticket,Type,About,Hours
1,Integration engineer,RUN,T-4101,service request,,8
1,Integration engineer,P-17,T-4102,vendor update,,7
1,Integration engineer,P-21,T-4103,build,,17
1,Integration contractor,RUN,T-4104,incident,,7
1,Integration contractor,P-21,T-4105,security fix,,8
1,Integration contractor,P-21,T-4106,build,,17
1,Developer 1,RUN,T-4107,vendor update,,5
1,Developer 1,P-17,T-4108,incident,,6
1,Developer 1,P-17,T-4109,build,,21
1,Developer 2,RUN,T-4110,security fix,,7
1,Developer 2,P-23,T-4111,service request,,4
1,Developer 2,P-27,T-4112,build,,21
1,Developer 3,RUN,T-4113,incident,,6
1,Developer 3,P-24,T-4114,incident,,5
1,Developer 3,P-23,T-4115,build,,21
1,Agency developer,RUN,T-4116,service request,,5
1,Agency developer,P-17,T-4117,vendor update,,6
1,Agency developer,P-24,T-4118,build,,21
1,Platform admin 1,RUN,T-4119,incident,,7
1,Platform admin 1,P-24,T-4120,security fix,,9
1,Platform admin 1,RUN,T-4121,build,,5
1,Platform admin 1,P-26,T-4122,build,,11
1,Platform admin 2,RUN,T-4123,vendor update,,9
1,Platform admin 2,P-22,T-4124,incident,,6
1,Platform admin 2,P-22,T-4125,build,,17
1,Platform admin 3,RUN,T-4126,security fix,,8
1,Platform admin 3,P-24,T-4127,service request,,7
1,Platform admin 3,P-24,T-4128,build,,17
1,Release manager,RUN,T-4129,incident,,5
1,Release manager,P-21,T-4130,incident,,5
1,Release manager,P-23,T-4131,build,,22
1,Test analyst,RUN,T-4132,service request,,4
1,Test analyst,P-17,T-4133,vendor update,,6
1,Test analyst,P-21,T-4134,build,,22
2,Integration engineer,RUN,T-4135,incident,,11
2,Integration engineer,P-21,T-4136,security fix,,7
2,Integration engineer,P-21,T-4137,build,,14
2,Integration contractor,RUN,T-4138,vendor update,,10
2,Integration contractor,P-17,T-4139,incident,,8
2,Integration contractor,P-21,T-4140,build,,14
2,Developer 1,RUN,T-4141,security fix,,5
2,Developer 1,P-24,T-4142,service request,,5
2,Developer 1,P-17,T-4143,build,,22
2,Developer 2,RUN,T-4144,incident,,4
2,Developer 2,P-17,T-4145,incident,,6
2,Developer 2,P-27,T-4146,build,,22
2,Developer 3,RUN,T-4147,service request,,6
2,Developer 3,P-23,T-4148,vendor update,,4
2,Developer 3,P-23,T-4149,build,,22
2,Agency developer,RUN,T-4150,incident,,5
2,Agency developer,P-24,T-4151,security fix,,5
2,Agency developer,P-24,T-4152,build,,22
2,Platform admin 1,RUN,T-4153,vendor update,,7
2,Platform admin 1,P-22,T-4154,incident,,7
2,Platform admin 1,P-26,T-4155,build,,18
2,Platform admin 2,RUN,T-4156,security fix,,6
2,Platform admin 2,P-24,T-4157,service request,,8
2,Platform admin 2,P-22,T-4158,build,,18
2,Platform admin 3,RUN,T-4159,incident,,8
2,Platform admin 3,P-22,T-4160,incident,,6
2,Platform admin 3,P-24,T-4161,build,,18
2,Release manager,RUN,T-4162,service request,,4
2,Release manager,P-17,T-4163,vendor update,,4
2,Release manager,P-23,T-4164,build,,24
2,Test analyst,RUN,T-4165,incident,,4
2,Test analyst,P-21,T-4166,security fix,,4
2,Test analyst,P-21,T-4167,build,,24
3,Integration engineer,RUN,T-4168,vendor update,,9
3,Integration engineer,P-17,T-4169,incident,,11
3,Integration engineer,P-21,T-4170,build,,12
3,Integration contractor,RUN,T-4171,security fix,,12
3,Integration contractor,P-21,T-4172,service request,,8
3,Integration contractor,P-21,T-4173,build,,12
3,Developer 1,RUN,T-4174,incident,,7
3,Developer 1,P-23,T-4175,incident,,6
3,Developer 1,P-24,T-4176,build,,19
3,Developer 2,RUN,T-4177,service request,,6
3,Developer 2,P-24,T-4178,vendor update,,7
3,Developer 2,P-27,T-4179,build,,19
3,Developer 3,RUN,T-4180,incident,,6
3,Developer 3,P-17,T-4181,security fix,,7
3,Developer 3,P-23,T-4182,build,,19
3,Agency developer,RUN,T-4183,vendor update,,8
3,Agency developer,P-23,T-4184,incident,,5
3,Agency developer,P-24,T-4185,build,,19
3,Platform admin 1,RUN,T-4186,security fix,,9
3,Platform admin 1,P-24,T-4187,service request,,7
3,Platform admin 1,P-26,T-4188,build,,16
3,Platform admin 2,RUN,T-4189,incident,,8
3,Platform admin 2,P-22,T-4190,incident,,8
3,Platform admin 2,P-22,T-4191,build,,16
3,Platform admin 3,RUN,T-4192,service request,,7
3,Platform admin 3,P-24,T-4193,vendor update,,9
3,Platform admin 3,P-24,T-4194,build,,16
3,Release manager,RUN,T-4195,incident,,7
3,Release manager,P-21,T-4196,security fix,,5
3,Release manager,P-23,T-4197,build,,20
3,Test analyst,RUN,T-4198,vendor update,,7
3,Test analyst,P-17,T-4199,incident,,5
3,Test analyst,P-21,T-4200,build,,20
4,Integration engineer,RUN,T-4201,security fix,,7
4,Integration engineer,P-21,T-4202,service request,,8
4,Integration engineer,P-21,T-4203,build,,17
4,Integration contractor,RUN,T-4204,incident,,7
4,Integration contractor,P-17,T-4205,incident,,8
4,Integration contractor,P-21,T-4206,build,,17
4,Developer 1,RUN,T-4207,service request,,8
4,Developer 1,P-17,T-4208,vendor update,,5
4,Developer 1,P-24,T-4209,build,,19
4,Developer 2,RUN,T-4210,incident,,6
4,Developer 2,P-23,T-4211,security fix,,5
4,Developer 2,P-27,T-4212,build,,21
4,Developer 3,RUN,T-4213,vendor update,,5
4,Developer 3,P-24,T-4214,incident,,6
4,Developer 3,P-23,T-4215,build,,21
4,Agency developer,RUN,T-4216,security fix,,5
4,Agency developer,P-17,T-4217,service request,,6
4,Agency developer,P-24,T-4218,build,,21
4,Platform admin 1,RUN,T-4219,incident,,10
4,Platform admin 1,P-22,T-4220,incident,,6
4,Platform admin 1,RUN,T-4221,build,,5
4,Platform admin 1,P-26,T-4222,build,,11
4,Platform admin 2,RUN,T-4223,service request,,8
4,Platform admin 2,P-24,T-4224,vendor update,,6
4,Platform admin 2,P-22,T-4225,build,,18
4,Platform admin 3,RUN,T-4226,incident,,7
4,Platform admin 3,P-22,T-4227,security fix,,7
4,Platform admin 3,P-24,T-4228,build,,18
4,Release manager,RUN,T-4229,vendor update,,4
4,Release manager,P-17,T-4230,incident,,5
4,Release manager,P-23,T-4231,build,,23
4,Test analyst,RUN,T-4232,security fix,,5
4,Test analyst,P-21,T-4233,service request,,4
4,Test analyst,P-21,T-4234,build,,23
5,Integration engineer,RUN,T-4235,incident,,12
5,Integration engineer,P-17,T-4236,incident,,9
5,Integration engineer,P-21,T-4237,build,,11
5,Integration contractor,RUN,T-4238,service request,,10
5,Integration contractor,P-21,T-4239,vendor update,,11
5,Integration contractor,P-21,T-4240,build,,11
5,Developer 1,RUN,T-4241,incident,,6
5,Developer 1,P-24,T-4242,security fix,,8
5,Developer 1,P-24,T-4243,build,,18
5,Developer 2,RUN,T-4244,vendor update,,7
5,Developer 2,P-17,T-4245,incident,,5
5,Developer 2,P-27,T-4246,build,,20
5,Developer 3,RUN,T-4247,security fix,,7
5,Developer 3,P-23,T-4248,service request,,5
5,Developer 3,P-23,T-4249,build,,20
5,Agency developer,RUN,T-4250,incident,,6
5,Agency developer,P-24,T-4251,incident,,6
5,Agency developer,P-24,T-4252,build,,20
5,Platform admin 1,RUN,T-4253,service request,,8
5,Platform admin 1,P-24,T-4254,vendor update,,10
5,Platform admin 1,P-26,T-4255,build,,14
5,Platform admin 2,RUN,T-4256,incident,,10
5,Platform admin 2,P-22,T-4257,security fix,,6
5,Platform admin 2,P-22,T-4258,build,,16
5,Platform admin 3,RUN,T-4259,vendor update,,9
5,Platform admin 3,P-24,T-4260,incident,,7
5,Platform admin 3,P-24,T-4261,build,,16
5,Release manager,RUN,T-4262,security fix,,6
5,Release manager,P-21,T-4263,service request,,7
5,Release manager,P-23,T-4264,build,,19
5,Test analyst,RUN,T-4265,incident,,6
5,Test analyst,P-17,T-4266,incident,,7
5,Test analyst,P-21,T-4267,build,,19
6,Integration engineer,RUN,T-4268,service request,,14
6,Integration engineer,P-21,T-4269,vendor update,,9
6,Integration engineer,P-21,T-4270,build,,9
6,Integration contractor,RUN,T-4271,incident,,13
6,Integration contractor,P-17,T-4272,security fix,,10
6,Integration contractor,P-21,T-4273,build,,9
6,Developer 1,RUN,T-4274,vendor update,,8
6,Developer 1,P-23,T-4275,incident,,9
6,Developer 1,P-24,T-4276,build,,15
6,Developer 2,RUN,T-4277,security fix,,7
6,Developer 2,P-24,T-4278,service request,,8
6,Developer 2,P-27,T-4279,build,,17
6,Developer 3,RUN,T-4280,incident,,9
6,Developer 3,P-17,T-4281,incident,,6
6,Developer 3,P-23,T-4282,build,,17
6,Agency developer,RUN,T-4283,service request,,8
6,Agency developer,P-23,T-4284,vendor update,,7
6,Agency developer,P-24,T-4285,build,,17
6,Platform admin 1,RUN,T-4286,incident,,10
6,Platform admin 1,P-22,T-4287,security fix,,10
6,Platform admin 1,P-26,T-4288,build,,12
6,Platform admin 2,RUN,T-4289,vendor update,,8
6,Platform admin 2,P-24,T-4290,incident,,10
6,Platform admin 2,P-22,T-4291,build,,14
6,Platform admin 3,RUN,T-4292,security fix,,11
6,Platform admin 3,P-22,T-4293,service request,,7
6,Platform admin 3,P-24,T-4294,build,,14
6,Release manager,RUN,T-4295,incident,,8
6,Release manager,P-17,T-4296,incident,,7
6,Release manager,P-23,T-4297,build,,17
6,Test analyst,RUN,T-4298,service request,,7
6,Test analyst,P-21,T-4299,vendor update,,8
6,Test analyst,P-21,T-4300,build,,17
7,Integration engineer,RUN,T-4301,incident,,6
7,Integration engineer,P-17,T-4302,defect,P-17,8
7,Integration engineer,P-21,T-4303,build,,18
7,Integration contractor,RUN,T-4304,vendor update,,8
7,Integration contractor,P-21,T-4305,incident,,6
7,Integration contractor,P-21,T-4306,build,,18
7,Developer 1,RUN,T-4307,security fix,,7
7,Developer 1,P-17,T-4308,defect,P-17,5
7,Developer 1,P-24,T-4309,build,,20
7,Developer 2,RUN,T-4310,incident,,6
7,Developer 2,P-23,T-4311,incident,,6
7,Developer 2,P-27,T-4312,build,,20
7,Developer 3,RUN,T-4313,service request,,5
7,Developer 3,P-24,T-4314,vendor update,,7
7,Developer 3,P-23,T-4315,build,,20
7,Agency developer,RUN,T-4316,incident,,7
7,Agency developer,P-17,T-4317,defect,P-17,5
7,Agency developer,P-24,T-4318,build,,20
7,Platform admin 1,RUN,T-4319,vendor update,,9
7,Platform admin 1,P-24,T-4320,incident,,7
7,Platform admin 1,RUN,T-4321,build,,5
7,Platform admin 1,P-26,T-4322,build,,11
7,Platform admin 2,RUN,T-4323,security fix,,8
7,Platform admin 2,P-22,T-4324,service request,,8
7,Platform admin 2,P-22,T-4325,build,,16
7,Platform admin 3,RUN,T-4326,incident,,7
7,Platform admin 3,P-24,T-4327,incident,,9
7,Platform admin 3,P-24,T-4328,build,,16
7,Release manager,RUN,T-4329,service request,,7
7,Release manager,P-21,T-4330,vendor update,,4
7,Release manager,P-23,T-4331,build,,21
7,Test analyst,RUN,T-4332,incident,,6
7,Test analyst,P-17,T-4333,defect,P-17,5
7,Test analyst,P-21,T-4334,build,,21
8,Integration engineer,RUN,T-4335,vendor update,,6
8,Integration engineer,P-21,T-4336,incident,,7
8,Integration engineer,P-21,T-4337,build,,19
8,Integration contractor,RUN,T-4338,security fix,,6
8,Integration contractor,P-17,T-4339,defect,P-17,7
8,Integration contractor,P-21,T-4340,build,,19
8,Developer 1,RUN,T-4341,incident,,7
8,Developer 1,P-24,T-4342,incident,,4
8,Developer 1,P-24,T-4343,build,,21
8,Developer 2,RUN,T-4344,service request,,6
8,Developer 2,P-17,T-4345,defect,P-17,5
8,Developer 2,P-18,T-4346,defect,P-18,6
8,Developer 2,P-27,T-4347,build,,15
8,Developer 3,RUN,T-4348,incident,,5
8,Developer 3,P-23,T-4349,security fix,,6
8,Developer 3,P-23,T-4350,build,,21
8,Agency developer,RUN,T-4351,vendor update,,5
8,Agency developer,P-24,T-4352,incident,,6
8,Agency developer,P-24,T-4353,build,,21
8,Platform admin 1,RUN,T-4354,security fix,,10
8,Platform admin 1,P-22,T-4355,service request,,6
8,Platform admin 1,P-26,T-4356,build,,16
8,Platform admin 2,RUN,T-4357,incident,,8
8,Platform admin 2,P-24,T-4358,incident,,6
8,Platform admin 2,P-22,T-4359,build,,18
8,Platform admin 3,RUN,T-4360,service request,,7
8,Platform admin 3,P-22,T-4361,vendor update,,7
8,Platform admin 3,P-24,T-4362,build,,18
8,Release manager,RUN,T-4363,incident,,4
8,Release manager,P-17,T-4364,defect,P-17,5
8,Release manager,P-23,T-4365,build,,23
8,Test analyst,RUN,T-4366,vendor update,,5
8,Test analyst,P-21,T-4367,incident,,4
8,Test analyst,P-21,T-4368,build,,23
9,Integration engineer,RUN,T-4369,security fix,,8
9,Integration engineer,P-17,T-4370,defect,P-17,7
9,Integration engineer,P-21,T-4371,build,,17
9,Integration contractor,RUN,T-4372,incident,,7
9,Integration contractor,P-21,T-4373,incident,,8
9,Integration contractor,P-21,T-4374,build,,17
9,Developer 1,RUN,T-4375,service request,,7
9,Developer 1,P-23,T-4376,vendor update,,8
9,Developer 1,P-24,T-4377,build,,17
9,Developer 2,RUN,T-4378,incident,,8
9,Developer 2,P-24,T-4379,security fix,,5
9,Developer 2,P-18,T-4380,defect,P-18,6
9,Developer 2,P-27,T-4381,build,,13
9,Developer 3,RUN,T-4382,vendor update,,7
9,Developer 3,P-17,T-4383,defect,P-17,6
9,Developer 3,P-23,T-4384,build,,19
9,Agency developer,RUN,T-4385,security fix,,6
9,Agency developer,P-23,T-4386,service request,,7
9,Agency developer,P-24,T-4387,build,,19
9,Platform admin 1,RUN,T-4388,incident,,8
9,Platform admin 1,P-24,T-4389,incident,,10
9,Platform admin 1,P-26,T-4390,build,,14
9,Platform admin 2,RUN,T-4391,service request,,10
9,Platform admin 2,P-22,T-4392,vendor update,,6
9,Platform admin 2,P-22,T-4393,build,,16
9,Platform admin 3,RUN,T-4394,incident,,9
9,Platform admin 3,P-24,T-4395,security fix,,7
9,Platform admin 3,P-24,T-4396,build,,16
9,Release manager,RUN,T-4397,vendor update,,6
9,Release manager,P-21,T-4398,incident,,6
9,Release manager,P-23,T-4399,build,,20
9,Test analyst,RUN,T-4400,security fix,,5
9,Test analyst,P-17,T-4401,defect,P-17,7
9,Test analyst,P-21,T-4402,build,,20
10,Integration engineer,RUN,T-4403,incident,,8
10,Integration engineer,P-21,T-4404,incident,,6
10,Integration engineer,P-21,T-4405,build,,18
10,Integration contractor,RUN,T-4406,service request,,8
10,Integration contractor,P-17,T-4407,defect,P-17,6
10,Integration contractor,P-21,T-4408,build,,18
10,Developer 1,RUN,T-4409,incident,,6
10,Developer 1,P-17,T-4410,defect,P-17,7
10,Developer 1,P-24,T-4411,build,,19
10,Developer 2,RUN,T-4412,vendor update,,5
10,Developer 2,P-23,T-4413,incident,,6
10,Developer 2,P-18,T-4414,defect,P-18,6
10,Developer 2,P-27,T-4415,build,,15
10,Developer 3,RUN,T-4416,security fix,,7
10,Developer 3,P-24,T-4417,service request,,4
10,Developer 3,P-23,T-4418,build,,21
10,Agency developer,RUN,T-4419,incident,,6
10,Agency developer,P-17,T-4420,defect,P-17,5
10,Agency developer,P-24,T-4421,build,,21
10,Platform admin 1,RUN,T-4422,service request,,8
10,Platform admin 1,P-22,T-4423,vendor update,,8
10,Platform admin 1,RUN,T-4424,build,,5
10,Platform admin 1,P-26,T-4425,build,,11
10,Platform admin 2,RUN,T-4426,incident,,7
10,Platform admin 2,P-24,T-4427,security fix,,8
10,Platform admin 2,P-22,T-4428,build,,17
10,Platform admin 3,RUN,T-4429,vendor update,,9
10,Platform admin 3,P-22,T-4430,incident,,6
10,Platform admin 3,P-24,T-4431,build,,17
10,Release manager,RUN,T-4432,security fix,,5
10,Release manager,P-17,T-4433,defect,P-17,5
10,Release manager,P-23,T-4434,build,,22
10,Test analyst,RUN,T-4435,incident,,5
10,Test analyst,P-21,T-4436,incident,,5
10,Test analyst,P-21,T-4437,build,,22
11,Integration engineer,RUN,T-4438,service request,,6
11,Integration engineer,P-17,T-4439,defect,P-17,7
11,Integration engineer,P-21,T-4440,build,,19
11,Integration contractor,RUN,T-4441,incident,,8
11,Integration contractor,P-21,T-4442,security fix,,5
11,Integration contractor,P-21,T-4443,build,,19
11,Developer 1,RUN,T-4444,vendor update,,7
11,Developer 1,P-24,T-4445,incident,,5
11,Developer 1,P-24,T-4446,build,,20
11,Developer 2,RUN,T-4447,security fix,,5
11,Developer 2,P-17,T-4448,defect,P-17,5
11,Developer 2,P-18,T-4449,defect,P-18,6
11,Developer 2,P-27,T-4450,build,,16
11,Developer 3,RUN,T-4451,incident,,4
11,Developer 3,P-23,T-4452,incident,,6
11,Developer 3,P-23,T-4453,build,,22
11,Agency developer,RUN,T-4454,service request,,6
11,Agency developer,P-24,T-4455,vendor update,,4
11,Agency developer,P-24,T-4456,build,,22
11,Platform admin 1,RUN,T-4457,incident,,8
11,Platform admin 1,P-24,T-4458,security fix,,6
11,Platform admin 1,P-26,T-4459,build,,18
11,Platform admin 2,RUN,T-4460,vendor update,,7
11,Platform admin 2,P-22,T-4461,incident,,7
11,Platform admin 2,P-22,T-4462,build,,18
11,Platform admin 3,RUN,T-4463,security fix,,6
11,Platform admin 3,P-24,T-4464,service request,,8
11,Platform admin 3,P-24,T-4465,build,,18
11,Release manager,RUN,T-4466,incident,,5
11,Release manager,P-21,T-4467,incident,,3
11,Release manager,P-23,T-4468,build,,24
11,Test analyst,RUN,T-4469,service request,,4
11,Test analyst,P-17,T-4470,defect,P-17,4
11,Test analyst,P-21,T-4471,build,,24
12,Integration engineer,RUN,T-4472,incident,,9
12,Integration engineer,P-21,T-4473,security fix,,10
12,Integration engineer,P-21,T-4474,build,,13
12,Integration contractor,RUN,T-4475,vendor update,,9
12,Integration contractor,P-17,T-4476,defect,P-17,10
12,Integration contractor,P-21,T-4477,build,,13
12,Developer 1,RUN,T-4478,security fix,,11
12,Developer 1,P-23,T-4479,service request,,7
12,Developer 1,P-24,T-4480,build,,14
12,Developer 2,RUN,T-4481,incident,,9
12,Developer 2,P-24,T-4482,incident,,7
12,Developer 2,P-27,T-4483,build,,16
12,Developer 3,RUN,T-4484,service request,,8
12,Developer 3,P-17,T-4485,defect,P-17,8
12,Developer 3,P-23,T-4486,build,,16
12,Agency developer,RUN,T-4487,incident,,7
12,Agency developer,P-23,T-4488,security fix,,9
12,Agency developer,P-24,T-4489,build,,16
12,Platform admin 1,RUN,T-4490,vendor update,,12
12,Platform admin 1,P-22,T-4491,incident,,8
12,Platform admin 1,P-26,T-4492,build,,12
12,Platform admin 2,RUN,T-4493,security fix,,11
12,Platform admin 2,P-24,T-4494,service request,,9
12,Platform admin 2,P-22,T-4495,build,,12
12,Platform admin 3,RUN,T-4496,incident,,10
12,Platform admin 3,P-22,T-4497,incident,,10
12,Platform admin 3,P-24,T-4498,build,,12
12,Release manager,RUN,T-4499,service request,,8
12,Release manager,P-17,T-4500,defect,P-17,9
12,Release manager,P-23,T-4501,build,,15
12,Test analyst,RUN,T-4502,incident,,10
12,Test analyst,P-21,T-4503,security fix,,7
12,Test analyst,P-21,T-4504,build,,15
13,Integration engineer,RUN,T-4505,vendor update,,8
13,Integration engineer,P-17,T-4506,defect,P-17,7
13,Integration engineer,P-21,T-4507,build,,17
13,Integration contractor,RUN,T-4508,security fix,,7
13,Integration contractor,P-21,T-4509,service request,,7
13,Integration contractor,P-21,T-4510,build,,18
13,Developer 1,RUN,T-4511,incident,,6
13,Developer 1,P-17,T-4512,defect,P-17,8
13,Developer 1,P-24,T-4513,build,,18
13,Developer 2,RUN,T-4514,service request,,7
13,Developer 2,P-23,T-4515,vendor update,,5
13,Developer 2,P-27,T-4516,build,,20
13,Developer 3,RUN,T-4517,incident,,7
13,Developer 3,P-24,T-4518,security fix,,5
13,Developer 3,P-23,T-4519,build,,20
13,Agency developer,RUN,T-4520,vendor update,,6
13,Agency developer,P-17,T-4521,defect,P-17,6
13,Agency developer,P-24,T-4522,build,,20
13,Platform admin 1,RUN,T-4523,security fix,,7
13,Platform admin 1,P-24,T-4524,service request,,9
13,Platform admin 1,RUN,T-4525,build,,5
13,Platform admin 1,P-26,T-4526,build,,11
13,Platform admin 2,RUN,T-4527,incident,,10
13,Platform admin 2,P-22,T-4528,incident,,6
13,Platform admin 2,P-22,T-4529,build,,16
13,Platform admin 3,RUN,T-4530,service request,,9
13,Platform admin 3,P-24,T-4531,vendor update,,7
13,Platform admin 3,P-24,T-4532,build,,16
13,Release manager,RUN,T-4533,incident,,6
13,Release manager,P-21,T-4534,security fix,,6
13,Release manager,P-23,T-4535,build,,20
13,Test analyst,RUN,T-4536,vendor update,,5
13,Test analyst,P-17,T-4537,defect,P-17,7
13,Test analyst,P-21,T-4538,build,,20
`,
};
