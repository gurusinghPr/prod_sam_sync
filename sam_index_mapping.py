final_mappings = {
    "properties": {
        "JobCode": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "filename": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "s3Path": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "generalDecisionNumber": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "state": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "county": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "constructionType": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "minimumWageCurrentStartDate": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "minimumWageCurrentEndDate": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "minimumWage": {
            "type": "float"
            # ,'fields': {
            # 'keyword': {
            #     'type': 'keyword',
            #     'ignore_above': 256
            # }
            # }
        },
        "jobHeading": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "jobName": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "job_groups": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "jobDescription": {
            "properties": {
                "location": {
                    "properties": {
                        "cities": {
                            "type": "text",
                            "fields": {
                                "keyword": {"type": "keyword", "ignore_above": 256}
                            },
                        },
                        "towns": {
                            "type": "text",
                            "fields": {
                                "keyword": {"type": "keyword", "ignore_above": 256}
                            },
                        },
                        "counties": {
                            "type": "text",
                            "fields": {
                                "keyword": {"type": "keyword", "ignore_above": 256}
                            },
                        },
                        "includingCities": {
                            "type": "text",
                            "fields": {
                                "keyword": {"type": "keyword", "ignore_above": 256}
                            },
                        },
                        "excludingCities": {
                            "type": "text",
                            "fields": {
                                "keyword": {"type": "keyword", "ignore_above": 256}
                            },
                        },
                        "includingTowns": {
                            "type": "text",
                            "fields": {
                                "keyword": {"type": "keyword", "ignore_above": 256}
                            },
                        },
                        "excludingTowns": {
                            "type": "text",
                            "fields": {
                                "keyword": {"type": "keyword", "ignore_above": 256}
                            },
                        },
                        "chapter": {
                            "type": "text",
                            "fields": {
                                "keyword": {"type": "keyword", "ignore_above": 256}
                            },
                        },
                        "otherInformation": {
                            "type": "text",
                            "fields": {
                                "keyword": {"type": "keyword", "ignore_above": 256}
                            },
                        },
                    }
                }
            }
        },
        "Rate": {
            "type": "float"
            # ,'fields': {
            # 'keyword': {
            #     'type': 'keyword',
            #     'ignore_above': 256
            # }
            # }
        },
        "Fringe": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "additionalFringeCalculation": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "Footnotes": {
            "type": "object",
            "properties": {
                "vacation": {
                    "type": "text",
                    "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
                },
                "holiday": {
                    "type": "text",
                    "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
                },
                "sickLeave": {
                    "type": "text",
                    "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
                },
                "scopeOfWork": {
                    "type": "text",
                    "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
                },
                "otherFootnotes": {"type": "object"},
            },
        },
        "isOperator": {"type": "boolean"},
        "job_category": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "hasAsterisk": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "jobZone": {
            "properties": {
                "zone_description": {
                    "type": "nested",
                    "properties": {
                        "location_name": {"type": "text"},
                        "lower_limit": {"type": "text"},
                        "upper_limit": {"type": "text"},
                        "unit": {"type": "keyword"},
                        "additional_pay": {"type": "text"},
                        "Latitude&Longitude": {"type": "geo_point"},
                    },
                }
            }
        },
        "jobArea": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "premiumPay": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "incentivePay": {
            "type": "nested",
            "properties": {
                "job": {"type": "text", "fields": {"keyword": {"type": "keyword"}}},
                "rate": {"type": "float"},
            },
        },
        "Latitude&Longitude": {
            "type": "object",
            "properties": {
                "location1_name": {"type": "geo_point"},
                "location2_name": {"type": "geo_point"},
                "location3_name": {"type": "geo_point"},
                "location4_name": {"type": "geo_point"},
                "location5_name": {"type": "geo_point"},
            },
        },
        "otherInformation": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "outlierInformation": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "location1_name": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "location2_name": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "location3_name": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "location4_name": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "location5_name": {
            "type": "text",
            "fields": {"keyword": {"type": "keyword", "ignore_above": 256}},
        },
        "additionalRateInfo": {
            "type": "nested",
            "properties": {
                "additional_rate_question": {"type": "text"},
                "additional_rate_list": {
                    "type": "nested",
                    "properties": {
                        "lower_limit": {"type": "float"},
                        "upper_limit": {"type": "float"},
                        "additional_rate": {"type": "float"},
                    },
                },
            },
        },
        "IncentiveQuestions": {
            "type": "nested",
            "properties": {
                "Question": {"type": "text"},
                "reason": {"type": "text"},
                "Responses": {
                    "type": "nested",
                    "properties": {
                        "Response": {"type": "text"},
                        "Incentive": {"type": "text"},
                    },
                },
            },
        },
        # From here
        "jobnameAndInformationVector": {
            "type": "dense_vector",
            "dims": 768,
            "index": True,
            "similarity": "cosine",
        },
        "indexedAt": {
            "type": "date",
            "format": "strict_date_optional_time"
        }
    }
}
